"""Stand-in for the deployed Flask app (same three endpoints as the paper).
Risk here is a simple rule, NOT the XGBoost model. It exists only to test the bot."""
import threading

from flask import Flask, jsonify, request
from werkzeug.serving import make_server


def create_app():
    app = Flask(__name__)
    app.records = []
    app.fail = False

    TYPES = {"Papad", "Pickle", "Snacks", "Tiffin"}   # the real app rejects anything else

    @app.post("/api/records")
    def post_record():
        if app.fail:
            return jsonify(error="down"), 503
        d = request.get_json(force=True)
        if not d.get("business_id"):
            return jsonify(error="business_id is required."), 400
        try:
            rec = dict(business_id=d["business_id"], business_type=d["business_type"],
                       quantity_produced=float(d["quantity_produced"]), quantity_sold=float(d["quantity_sold"]),
                       selling_price=float(d["selling_price"]), expenses=float(d["expenses"]))
        except (KeyError, TypeError, ValueError):
            return jsonify(error="Missing or invalid fields."), 400
        if rec["business_type"] not in TYPES:
            return jsonify(error=f"Unknown business type: {rec['business_type']}"), 400
        rec["revenue"] = rec["quantity_sold"] * rec["selling_price"]
        rec["profit"] = rec["revenue"] - rec["expenses"]
        app.records.append(rec)
        return jsonify(status="ok", record=rec)

    @app.post("/api/reset")
    def reset():
        if app.fail:
            return jsonify(error="down"), 503
        bid = (request.get_json(silent=True) or {}).get("business_id")
        if not bid:
            return jsonify(error="business_id is required."), 400
        app.records[:] = [r for r in app.records if r["business_id"] != bid]
        return jsonify(status="ok")

    @app.get("/api/records")
    def list_records():
        bid = request.args.get("business_id")
        if not bid:
            return jsonify(error="business_id is required."), 400
        return jsonify([r for r in app.records if r["business_id"] == bid])

    @app.get("/api/risk-assessment")
    def risk():
        if app.fail:
            return jsonify(error="down"), 503
        bid = request.args.get("business_id")
        if not bid:
            return jsonify(error="business_id is required."), 400
        rs = [r for r in app.records if r["business_id"] == bid]
        if not rs:
            return jsonify(status="no_data")
        if len(rs) < 2:
            return jsonify(status="need_more_data")
        prev, last = rs[-2], rs[-1]
        warnings = []
        if last["profit"] < prev["profit"]:
            warnings.append("Profit has decreased compared with the previous record.")
        if last["expenses"] > prev["expenses"]:
            warnings.append("Expenses have increased.")
        bad = last["profit"] < prev["profit"] * 0.95
        return jsonify(status="ok", prediction=int(bad), risk_label="At Risk" if bad else "Stable",
                       band="at_risk" if bad else "stable", band_label="x", probability=0.7 if bad else 0.05,
                       warnings=warnings, recommendations=[], latest_record=last)

    return app


class Server:
    def __init__(self):
        self.app = create_app()
        self.srv = make_server("127.0.0.1", 0, self.app)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        self.t = threading.Thread(target=self.srv.serve_forever, daemon=True)

    def __enter__(self):
        self.t.start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
