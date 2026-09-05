"""Risk-assessment and reset endpoints.

Identical behaviour to the original app.py — same URLs, same JSON
shapes — moved into a blueprint and delegating to services/risk_service.
"""
from flask import Blueprint, jsonify

from services import risk_service
from utils.file_utils import reset_records

risk_bp = Blueprint("risk", __name__)


@risk_bp.route("/api/risk-assessment", methods=["GET"])
def api_risk_assessment():
    return jsonify(risk_service.assess_latest_record())


@risk_bp.route("/api/reset", methods=["POST"])
def api_reset():
    reset_records()
    return jsonify({"status": "ok"})