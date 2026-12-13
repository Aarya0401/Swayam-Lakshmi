"""
Swayam Lakshmi — Flask backend (entry point)

This file only wires the application together now. Business logic has
moved into services/, HTTP routes into routes/, and small shared
helpers into utils/. Every original endpoint behaves identically to
before:

    GET  /
    GET  /api/business-types
    GET  /api/records
    POST /api/records
    GET  /api/risk-assessment
    POST /api/reset

New endpoints added since the original single-file app.py:

    POST /api/speech            (voice transaction pipeline, browser/manual-test)
    POST /api/ocr                (OCR transaction pipeline, browser/manual-test)
    POST /api/hardware/audio     (ESP32-S3 + INMP441 mic, over Wi-Fi)
    POST /api/hardware/image     (ESP32-CAM, over Wi-Fi)
    GET  /api/hardware/status    (device readiness check)

The existing RandomForestClassifier and LabelEncoder are loaded and
used exactly as before (see services/feature_service.py and
services/risk_service.py) — nothing about the model or the frontend
templates/CSS/JS has changed.
"""
import os
import re
import threading

from flask import Flask, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

from routes.hardware_routes import hardware_bp
from routes.demo_routes import demo_bp
from routes.risk_routes import risk_bp
from routes.transaction_routes import transaction_bp
from routes.upload_routes import upload_bp
from services import feature_service, risk_service
from utils.rate_limit import SlidingWindowLimiter, is_public_ip
from utils.file_utils import (
    MAX_AUDIO_UPLOAD_BYTES,
    MAX_IMAGE_UPLOAD_BYTES,
    ensure_data_file,
    ensure_hardware_dirs,
    ensure_upload_dir,
)


def create_app():
    app = Flask(__name__)

    # Hard cap on request body size at the Flask/Werkzeug level, ahead
    # of any per-endpoint validation in utils/file_utils.py — this
    # rejects an oversized upload before it's fully read into memory,
    # not just after. Sized to the larger of the two device upload
    # limits plus headroom for multipart overhead.
    app.config["MAX_CONTENT_LENGTH"] = max(MAX_AUDIO_UPLOAD_BYTES, MAX_IMAGE_UPLOAD_BYTES) + (1 * 1024 * 1024)

    @app.errorhandler(413)
    def handle_too_large(_err):
        return jsonify({
            "status": "error",
            "error": "Upload too large.",
        }), 413

    # business_id is chosen by the caller and ends up in the shared ledger (and a Google Sheet), so only
    # plain characters are allowed. This blocks spreadsheet formulas like =IMPORTDATA(...) and HTML.
    _BUSINESS_ID_OK = re.compile(r"^[A-Za-z0-9_+\-(). ]{1,80}$")

    @app.before_request
    def _check_business_id():
        if not request.path.startswith("/api/"):
            return None
        bid = request.args.get("business_id") or request.form.get("business_id")
        if bid is None and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            body = request.get_json(silent=True, force=True)
            if isinstance(body, dict):
                bid = body.get("business_id")
        if bid is not None and not _BUSINESS_ID_OK.match(str(bid)):
            return jsonify({"status": "error",
                            "error": "business_id may only contain letters, digits, spaces and + - _ ( ) ."}), 400
        return None

    # ---- Rate limits (stop business-id / PIN guessing and upload floods) -------------------------------------
    # Per client address, in memory. Behind a proxy (Cloud Run) the real address comes from X-Forwarded-For:
    # set SL_TRUSTED_PROXIES to the number of proxies in front (1 on Cloud Run; detected automatically via K_SERVICE).
    # If the address still looks private/loopback the limits are skipped (fail open), so a mis-set proxy can never
    # lock every user out at once. A one-time warning is printed.
    proxies = int(os.getenv("SL_TRUSTED_PROXIES", "1" if os.getenv("K_SERVICE") else "0"))
    if proxies:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxies)

    general = SlidingWindowLimiter(os.getenv("SL_RATE_GENERAL", "240"), 60)    # all /api calls per minute
    heavy = SlidingWindowLimiter(os.getenv("SL_RATE_HEAVY", "20"), 60)         # voice / photo uploads per minute
    misses = SlidingWindowLimiter(os.getenv("SL_RATE_MISSES", "60"), 600)      # lookups of ids that do not exist, per 10 min
    HEAVY = {"/api/speech", "/api/ocr", "/api/hardware/audio", "/api/hardware/image"}
    LOOKUP = {"/api/records", "/api/risk-assessment"}
    warned = {"done": False}

    def _client():
        ip = request.remote_addr or ""
        if is_public_ip(ip):
            return ip
        if not warned["done"]:
            warned["done"] = True
            print("[rate limit] client address looks private (%r): limits are OFF. Set SL_TRUSTED_PROXIES if behind a proxy." % ip, flush=True)
        return None

    def _too_many(limiter, ip):
        resp = jsonify({"status": "error", "error": "Too many requests. Please wait a little and try again."})
        resp.status_code = 429
        resp.headers["Retry-After"] = str(limiter.retry_after(ip))
        return resp

    @app.before_request
    def _rate_limit():
        if not request.path.startswith("/api/"):
            return None
        ip = _client()
        if ip is None:
            return None
        if not general.allow(ip):
            return _too_many(general, ip)
        if request.method == "POST" and request.path in HEAVY and not heavy.allow(ip):
            return _too_many(heavy, ip)
        if request.method == "GET" and request.path in LOOKUP and misses.is_blocked(ip):
            return _too_many(misses, ip)
        return None

    @app.after_request
    def _count_misses(resp):
        if request.method == "GET" and request.path in LOOKUP and resp.status_code == 200:
            ip = _client()
            if ip is not None:
                data = resp.get_json(silent=True)
                if data == [] or (isinstance(data, dict) and data.get("status") == "no_data"):
                    misses.hit(ip)
        return resp

    ensure_data_file()
    ensure_upload_dir()
    ensure_hardware_dirs()

    @app.route("/")
    def index():
        return render_template(
            "index.html", business_types=feature_service.get_business_types()
        )

    app.register_blueprint(transaction_bp)
    app.register_blueprint(risk_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(hardware_bp)
    app.register_blueprint(demo_bp)

    # Load the risk model in the background so the server starts at once.
    # Loading XGBoost can take several seconds (longer the first time on
    # some Windows laptops), and blocking startup made the app look frozen.
    def _warm_up():
        try:
            print("Loading the risk model in the background...", flush=True)
            risk_service.get_model()
            print("Risk model ready.", flush=True)
        except Exception as exc:
            print("Could not preload the risk model:", exc, flush=True)

    threading.Thread(target=_warm_up, daemon=True).start()

    return app


app = create_app()

if __name__ == "__main__":
    # debug is OFF unless FLASK_DEBUG=1 (debug mode on 0.0.0.0 exposes a remote code console).
    # Port 8080 matches the Dockerfile; gunicorn ignores this block in production.
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", host=os.getenv("HOST", "127.0.0.1"),
            port=int(os.getenv("PORT", "8080")))