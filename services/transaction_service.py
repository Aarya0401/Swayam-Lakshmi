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
    "Tiffin": ["tiffin", "tifin", "डबा", "डबे", "डिब्बा", "डिब्बे", "जेवण", "टिफिन"],
    "Pickle": ["pickle", "achar", "aachar", "लोणचं", "लोणचे", "अचार", "आचार"],
    "Papad": ["papad", "papar", "papadum", "buffered", "पापड", "पापड़"],
    "Snacks": ["snacks", "snack", "farsan", "नाश्ता", "फराळ", "खाऊ"],
}

FIELD_KEYWORDS = {
    "quantity_produced": ["produced", "produce", "made", "prepared", "banavl", "banavle", "बनवले", "बनवल", "तयार", "बनाए", "बनाया"],
    "quantity_sold": ["sold", "sales", "sale", "vikl", "vikle", "विकले", "विकल", "बेचे", "बेचा", "बिके", "बिका"],
    "selling_price": ["price", "rate", "kimmat", "किंमत", "दर", "भाव", "कीमत"],
    "expenses": ["expenses", "expense", "expenditure", "cost", "kharch", "खर्चा", "खर्च"],
}
FIELD_ORDER = ["quantity_produced", "quantity_sold", "selling_price", "expenses"]
MAX_WORD_GAP = 25   # a number further than this from a word is not linked to it (same rule as static/js/app.js)
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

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


def _normalize_spoken(text):
    return str(text).translate(_DEVANAGARI_DIGITS).lower()


def _detect_business_type(text):
    lower = _normalize_spoken(text)
    for biz_type, keywords in BUSINESS_TYPE_KEYWORDS.items():
        if any(k.lower() in lower for k in keywords):
            return biz_type
    return None


def _best_assignment(numbers, words):
    """Link the most fields to a number, then the smallest total distance, using each number once.
    gap = characters between a number and the nearest word of the field, before OR after it."""
    gaps = {f: {} for f in FIELD_ORDER}
    for w in words:
        for i, n in enumerate(numbers):
            if n["start"] >= w["end"]:
                g = n["start"] - w["end"]
            elif w["start"] >= n["end"]:
                g = w["start"] - n["end"]
            else:
                continue
            if g <= MAX_WORD_GAP and (i not in gaps[w["field"]] or g < gaps[w["field"]][i]):
                gaps[w["field"]][i] = g

    best = {"matched": -1, "total": 0, "pick": {}}
    used, pick = set(), {}

    def walk(k, matched, total):
        if k == len(FIELD_ORDER):
            if matched > best["matched"] or (matched == best["matched"] and total < best["total"]):
                best.update(matched=matched, total=total, pick=dict(pick))
            return
        f = FIELD_ORDER[k]
        for i in sorted(gaps[f]):
            if i in used:
                continue
            used.add(i)
            pick[f] = i
            walk(k + 1, matched + 1, total + gaps[f][i])
            used.discard(i)
            del pick[f]
        walk(k + 1, matched, total)              # this field stays unmatched

    walk(0, 0, 0)
    return best["pick"]


def extract_transaction_from_text(text):
    """Parse a transcript into whatever business fields it actually mentions.

    Each field is linked to the number closest to one of its words (before or after it: "produced 30" or "30 produced"),
    choosing the overall best fit, and each number is used once. Numbers that no word points at are used in the order
    they were spoken. Same algorithm as parseSpokenEntry() in static/js/app.js.

    Returns (fields, missing_fields):
      - fields only contains keys that were confidently detected
      - missing_fields lists whichever of REQUIRED_TRANSACTION_FIELDS weren't found; nothing is invented.
    """
    lower = _normalize_spoken(text)
    fields = {}

    business_type = _detect_business_type(text)
    if business_type:
        fields["business_type"] = business_type

    # plain numbers, or with thousands commas as Chrome sometimes writes them: 1,800  12,500  1,25,000
    number_pattern = r"\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
    numbers = [{"value": float(m.group(0).replace(",", "")), "start": m.start(), "end": m.end()}
               for m in re.finditer(number_pattern, lower)]
    words = []
    for field, keywords in FIELD_KEYWORDS.items():
        for k in keywords:
            kw = k.lower()
            at = lower.find(kw)
            while at != -1:
                words.append({"field": field, "start": at, "end": at + len(kw)})
                at = lower.find(kw, at + 1)

    pick = _best_assignment(numbers, words)
    used = set(pick.values())
    for field, i in pick.items():
        fields[field] = numbers[i]["value"]
    leftovers = [n for i, n in enumerate(numbers) if i not in used]
    for field in FIELD_ORDER:
        if field not in fields and leftovers:
            fields[field] = leftovers.pop(0)["value"]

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