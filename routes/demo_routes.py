"""POST /api/sample-data: load a sample business for the caller's business_id."""
from flask import Blueprint, jsonify, request

from services import demo_service

demo_bp = Blueprint("demo", __name__)


@demo_bp.route("/api/sample-data", methods=["POST"])
def api_sample_data():
    payload = request.get_json(silent=True) or {}
    business_id = payload.get("business_id")
    scenario = payload.get("scenario")

    if not business_id:
        return jsonify({"error": "business_id is required."}), 400

    try:
        cfg = demo_service.load_sample(business_id, scenario)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({
        "status": "ok",
        "scenario": scenario,
        "label": cfg["label"],
        "records": len(cfg["rows"]),
    })
