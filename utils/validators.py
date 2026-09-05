"""Input validation shared by the voice/OCR/hardware pipelines. NOTE:
the existing /api/records POST route intentionally keeps its own
original inline validation (see routes/transaction_routes.py) so its
error message/behaviour stays byte-for-byte identical to the
pre-refactor app.py. This module is for the new, stricter per-field
validation used by services/transaction_service.py's
validate_extracted_fields().
"""

REQUIRED_TRANSACTION_FIELDS = [
    "business_type",
    "quantity_produced",
    "quantity_sold",
    "selling_price",
    "expenses",
]


class ValidationError(Exception):
    """Raised when a record fails validation. Carries a user-facing message."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


def parse_positive_float(value, field_name):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"'{field_name}' must be a number.")
    if parsed < 0:
        raise ValidationError(f"'{field_name}' cannot be negative.")
    return parsed


def validate_business_type(business_type, valid_types):
    if business_type not in valid_types:
        raise ValidationError(f"Unknown business type: {business_type}")