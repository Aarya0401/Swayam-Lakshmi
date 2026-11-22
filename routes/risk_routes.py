"""Risk-assessment and reset endpoints.

Same URLs, same JSON shapes as before, now scoped to one business at a
time via a required business_id.
"""
from flask import Blueprint, jsonify, request

from services import risk_service
from utils.file_utils import reset_records

risk_bp = Blueprint("risk", __name__)


@risk_bp.route("/api/risk-assessment", methods=["GET"])
def api_risk_assessment():
    business_id = request.args.get("business_id")
    if not business_id:
        return jsonify({"error": "business_id is required."}), 400

    return jsonify(risk_service.assess_latest_record(business_id))


@risk_bp.route("/api/reset", methods=["POST"])
def api_reset():
    payload = request.get_json(silent=True) or {}
    business_id = payload.get("business_id") or request.args.get("business_id")
    if not business_id:
        return jsonify({"error": "business_id is required."}), 400

    reset_records(business_id)
    return jsonify({"status": "ok"})