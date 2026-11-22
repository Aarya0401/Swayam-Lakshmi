"""Browser/manual-test-facing voice and OCR transaction endpoints.

NOTE ON THIS FILE'S HISTORY: this file previously contained an
accidental copy of routes/risk_routes.py's content (defining a
risk_bp with /api/risk-assessment and /api/reset) instead of its own
upload_bp — that's why `from routes.upload_routes import upload_bp`
in app.py was failing with an ImportError. Reconstructed below to
match what app.py's module docstring and routes/hardware_routes.py
both already describe and depend on (hardware_routes.py explicitly
says its device endpoints "run it through the exact same STT/OCR ->
transaction extraction -> ... pipeline already used by the
browser-facing POST /api/speech and POST /api/ocr" — so these two
routes are that pipeline's entry point for browser/manual-test use).

Both routes below share the same shape as hardware_routes.py's
device-facing versions: accept a multipart file upload, run it
through services/speech_service.py or services/ocr_service.py, then
hand the resulting text to
services.transaction_service.build_transaction_response(), which is
the single shared place the extraction -> validation -> save -> risk
sequence actually lives.
"""
from flask import Blueprint, jsonify, request

from services import transaction_service
from services.ocr_service import OCRServiceError, extract_text_from_image
from services.speech_service import SpeechServiceError, transcribe_audio
from utils.file_utils import (
    ALLOWED_IMAGE_EXTENSIONS,
    delete_file_quietly,
    save_upload_temp,
)
from utils.response_utils import fail

upload_bp = Blueprint("upload", __name__)


@upload_bp.route("/api/speech", methods=["POST"])
def api_speech():
    """Accepts an audio clip from the browser (or a manual test client).

    Request: multipart/form-data with
      - file:     the audio clip (required)
      - language: BCP-47 code (optional, default 'mr-IN')

    Response: status ok/incomplete, extracted_fields, missing_fields,
    validation_errors, transcript, and — once complete — record +
    risk_assessment. Same shape as POST /api/hardware/audio.
    """
    if "file" not in request.files:
        return fail("No audio file was uploaded (expected form field 'file').", 400)

    audio_file = request.files["file"]
    if audio_file.filename == "":
        return fail("No audio file was selected.", 400)

    business_id = request.form.get("business_id")
    if not business_id:
        return fail("business_id is required.", 400)

    language = request.form.get("language", "mr-IN")

    try:
        transcript = transcribe_audio(audio_file, language=language)
    except SpeechServiceError as exc:
        return fail(exc.message, exc.status_code)

    result = transaction_service.build_transaction_response(transcript, business_id)
    result["source"] = "browser-audio"
    result["transcript"] = transcript
    return jsonify(result)


@upload_bp.route("/api/ocr", methods=["POST"])
def api_ocr():
    """Accepts a photo of a handwritten/printed record from the
    browser (or a manual test client).

    Request: multipart/form-data with
      - file: the image (required)

    Response: same shape as POST /api/hardware/image.
    """
    if "file" not in request.files:
        return fail("No image file was uploaded (expected form field 'file').", 400)

    image_file = request.files["file"]
    if image_file.filename == "":
        return fail("No image file was selected.", 400)

    business_id = request.form.get("business_id")
    if not business_id:
        return fail("business_id is required.", 400)

    try:
        saved_path = save_upload_temp(image_file, ALLOWED_IMAGE_EXTENSIONS)
    except ValueError as exc:
        return fail(str(exc), 400)

    try:
        ocr_text = extract_text_from_image(saved_path)
    except OCRServiceError as exc:
        return fail(exc.message, exc.status_code)
    finally:
        delete_file_quietly(saved_path)

    result = transaction_service.build_transaction_response(ocr_text, business_id)
    result["source"] = "browser-image"
    result["ocr_text"] = ocr_text
    return jsonify(result)
