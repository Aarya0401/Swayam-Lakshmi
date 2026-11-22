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
import threading

from flask import Flask, jsonify, render_template

from routes.hardware_routes import hardware_bp
from routes.demo_routes import demo_bp
from routes.risk_routes import risk_bp
from routes.transaction_routes import transaction_bp
from routes.upload_routes import upload_bp
from services import feature_service, risk_service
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
    app.run(debug=True, host="0.0.0.0", port=5000)