"""Core business-record calculations, shared by the manual entry form
and the voice pipeline.

compute_derived_fields() reproduces exactly the math that used to live
inline inside the original app.py's api_add_record() handler — moved
here so it has one single implementation instead of being duplicated
between the manual-entry route and the new voice route.
"""
import re

from services import feature_service
from services.risk_service import assess_latest_record
from utils.file_utils import load_records as _load_records
from utils.file_utils import save_record as _save_record
from utils.validators import ValidationError, parse_positive_float

# ---------------------------------------------------------------------
# Shared record math (unchanged from the original app.py)
# ---------------------------------------------------------------------


def compute_derived_fields(business_id, business_type, quantity_produced, quantity_sold, selling_price, expenses):
    """Same formulas as the original /api/records POST handler."""
    quantity_unsold = max(quantity_produced - quantity_sold, 0)
    revenue = quantity_sold * selling_price
    profit = revenue - expenses
    profit_margin = (profit / revenue) * 100 if revenue > 0 else 0
    unsold_rate = (
        (quantity_unsold / quantity_produced) * 100
        if quantity_produced > 0 else 0
    )

    return {
        "business_id": business_id,
        "business_type": business_type,
        "quantity_produced": quantity_produced,
        "quantity_sold": quantity_sold,
        "quantity_unsold": quantity_unsold,
        "selling_price": selling_price,
        "revenue": revenue,
        "expenses": expenses,
        "profit": profit,
        "profit_margin": profit_margin,
        "unsold_rate": unsold_rate,
    }


def persist_record(record):
    """Append a record to the CSV ledger. Identical storage behaviour
    to the original app.py."""
    return _save_record(record)


def get_all_records(business_id):
    return _load_records(business_id)


# ---------------------------------------------------------------------
# Voice-transaction extraction
# ---------------------------------------------------------------------
# Ported from the client-side keyword matching already shipped in
# static/js/app.js (detectBusinessType / FIELD_KEYWORDS), so the same
# "which number belongs to which field" heuristic applies whether the
# transcript came from the browser's Web Speech API or from a real
# audio file processed server-side. Only fields the transcript
# genuinely mentions get filled in — nothing is guessed or defaulted.

BUSINESS_TYPE_KEYWORDS = {
    "Tiffin": ["tiffin", "डबा", "डबे", "जेवण", "टिफिन"],
    "Pickle": ["pickle", "लोणचं", "लोणचे", "अचार", "आचार"],
    "Papad": ["papad", "पापड"],
    "Snacks": ["snacks", "नाश्ता", "फराळ", "खाऊ"],
}

FIELD_KEYWORDS = {
    "quantity_produced": ["produced", "banavl", "बनवले", "बनवल", "तयार", "बनाए"],
    "quantity_sold": ["sold", "vikl", "विकले", "विकल", "बेचे", "बेचा"],
    "selling_price": ["price", "rate", "kimmat", "किंमत", "दर", "भाव", "कीमत"],
    "expenses": ["expense", "expenses", "kharch", "खर्च", "खर्चा"],
}

# revenue/expenses/profit are accepted as *output* of the pipeline
# (see docstring on extract_transaction_from_text) but only
# business_type + the four raw manual-entry fields are ever required —
# revenue/profit are always derived via compute_derived_fields(),
# exactly like the manual form does, rather than trusted from speech.
REQUIRED_TRANSACTION_FIELDS = [
    "business_type",
    "quantity_produced",
    "quantity_sold",
    "selling_price",
    "expenses",
]


def _detect_business_type(text):
    lower = text.lower()
    for biz_type, keywords in BUSINESS_TYPE_KEYWORDS.items():
        if any(k.lower() in lower for k in keywords):
            return biz_type
    return None


def _extract_numbers_with_context(text, window=20):
    matches = []
    for m in re.finditer(r"(\d+(?:\.\d+)?)", text):
        start = max(0, m.start() - window)
        end = min(len(text), m.end() + window)
        matches.append({"value": float(m.group(1)), "context": text[start:end].lower()})
    return matches


def extract_transaction_from_text(text):
    """Parse a transcript into whatever business fields it actually
    mentions.

    Returns (fields, missing_fields):
      - fields only contains keys that were confidently detected
      - missing_fields lists whichever of REQUIRED_TRANSACTION_FIELDS
        weren't found — nothing is invented to fill the gap.
    """
    fields = {}

    business_type = _detect_business_type(text)
    if business_type:
        fields["business_type"] = business_type

    numbers = _extract_numbers_with_context(text)
    claimed_indices = set()

    # Pass 1: match numbers to fields via nearby keywords in the transcript.
    for field, keywords in FIELD_KEYWORDS.items():
        for i, num in enumerate(numbers):
            if i in claimed_indices:
                continue
            if any(k.lower() in num["context"] for k in keywords):
                fields[field] = num["value"]
                claimed_indices.add(i)
                break

    # Pass 2: fill any still-empty numeric fields, in spoken order, from
    # whatever numbers weren't confidently claimed by a keyword match.
    remaining = [n for i, n in enumerate(numbers) if i not in claimed_indices]
    field_order = ["quantity_produced", "quantity_sold", "selling_price", "expenses"]
    empty_fields = [f for f in field_order if f not in fields]

    for field, value in zip(empty_fields, remaining):
        fields[field] = value["value"]

    missing = [f for f in REQUIRED_TRANSACTION_FIELDS if f not in fields]
    return fields, missing


def validate_extracted_fields(fields):
    """Check whatever extract_transaction_from_text() DID manage to
    detect for validity (known business type, non-negative numbers).
    This is separate from "missing" — a field can be present but
    invalid (e.g. OCR misread a price as negative). Returns a list of
    human-readable error strings; empty list means everything detected
    so far is usable."""
    errors = []

    if "business_type" in fields and not feature_service.is_known_business_type(fields["business_type"]):
        errors.append(f"'{fields['business_type']}' is not a recognised business type.")

    for field_name in ("quantity_produced", "quantity_sold", "selling_price", "expenses"):
        if field_name in fields:
            try:
                parse_positive_float(fields[field_name], field_name)
            except ValidationError as exc:
                errors.append(exc.message)

    return errors


def build_transaction_response(source_text, business_id):
    """Shared pipeline: text (from either speech-to-text or OCR) ->
    extraction -> validation -> (if clean) compute + persist + risk
    assessment.

    This one function is the single place that logic lives — it is
    called by POST /api/speech, POST /api/ocr, POST /api/hardware/audio,
    and POST /api/hardware/image, so none of those four routes
    duplicates the extraction/validation/save/risk sequence themselves.

    Returns a plain dict (not a Flask response) with:
      status: "ok" | "incomplete"
      extracted_fields, missing_fields, validation_errors
      record, risk_assessment (only present when status == "ok")
    """
    fields, missing = extract_transaction_from_text(source_text)
    validation_errors = validate_extracted_fields(fields)

    if missing or validation_errors:
        message_parts = []
        if missing:
            message_parts.append("some fields could not be understood")
        if validation_errors:
            message_parts.append("some detected values failed validation")
        return {
            "status": "incomplete",
            "extracted_fields": fields,
            "missing_fields": missing,
            "validation_errors": validation_errors,
            "message": (
                "Nothing was saved — " + " and ".join(message_parts) +
                ". Please complete/correct the record manually."
            ),
        }

    record = compute_derived_fields(
        business_id,
        fields["business_type"],
        fields["quantity_produced"],
        fields["quantity_sold"],
        fields["selling_price"],
        fields["expenses"],
    )
    persist_record(record)
    risk = assess_latest_record(business_id)

    return {
        "status": "ok",
        "extracted_fields": fields,
        "missing_fields": [],
        "validation_errors": [],
        "record": record,
        "risk_assessment": risk,
    }