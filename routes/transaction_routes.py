"""Routes for business-type lookup and record CRUD.

Behaviourally identical to the original app.py endpoints — same URLs,
same methods, same status codes, same JSON shapes — just moved into a
blueprint and delegating the actual work to services/.
"""
from flask import Blueprint, jsonify, request

from services import feature_service, transaction_service

transaction_bp = Blueprint("transaction", __name__)


@transaction_bp.route("/api/business-types")
def api_business_types():
    return jsonify(feature_service.get_business_types())


@transaction_bp.route("/api/records", methods=["GET"])
def api_get_records():
    business_id = request.args.get("business_id")
    if not business_id:
        return jsonify({"error": "business_id is required."}), 400

    df = transaction_service.get_all_records(business_id)
    return jsonify(df.to_dict(orient="records"))


@transaction_bp.route("/api/records", methods=["POST"])
def api_add_record():
    payload = request.get_json(force=True)
    if not isinstance(payload, dict):   # a list or null body used to crash with a 500
        return jsonify({"error": "Missing or invalid fields."}), 400

    business_id = payload.get("business_id")
    if not business_id:
        return jsonify({"error": "business_id is required."}), 400

    # Intentionally kept as the exact original inline validation (same
    # exception types, same error message/status) rather than routed
    # through utils/validators.py, so this endpoint's contract is
    # byte-for-byte unchanged from the pre-refactor app.py.
    try:
        business_type = payload["business_type"]
        quantity_produced = float(payload["quantity_produced"])
        quantity_sold = float(payload["quantity_sold"])
        selling_price = float(payload["selling_price"])
        expenses = float(payload["expenses"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Missing or invalid fields."}), 400

    if not feature_service.is_known_business_type(business_type):
        return jsonify({"error": f"Unknown business type: {business_type}"}), 400

    record = transaction_service.compute_derived_fields(
        business_id, business_type, quantity_produced, quantity_sold, selling_price, expenses
    )
    transaction_service.persist_record(record)

    return jsonify({"status": "ok", "record": record})