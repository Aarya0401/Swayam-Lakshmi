"""ESP32-S3 (INMP441 mic) / ESP32-CAM device-facing endpoints.

Both boards are real physical hardware talking to this Flask app over
Wi-Fi — nothing here assumes or requires a simulated mic/camera. Each
endpoint accepts whatever the device POSTs as a file upload, validates
it, stages it briefly under uploads/audio/ or uploads/images/, and
runs it through the exact same STT/OCR -> transaction extraction ->
validation -> CSV -> risk pipeline already used by the browser-facing
POST /api/speech and POST /api/ocr (via
services.transaction_service.build_transaction_response()) — none of
that logic is duplicated here.

Uploaded files are deleted again as soon as processing finishes
(success or failure), and uploads/ is never registered as a static
folder, so a device upload is never reachable by URL.
"""
from flask import Blueprint, jsonify, request

from services import feature_service, transaction_service
from services.ocr_service import OCRServiceError, extract_text_from_image
from services.speech_service import SpeechServiceError, transcribe_audio_file
from utils.file_utils import (
    ALLOWED_AUDIO_EXTENSIONS,
    ALLOWED_IMAGE_EXTENSIONS,
    HARDWARE_AUDIO_DIR,
    HARDWARE_IMAGE_DIR,
    MAX_AUDIO_UPLOAD_BYTES,
    MAX_IMAGE_UPLOAD_BYTES,
    delete_file_quietly,
    save_hardware_upload,
)
from utils.response_utils import fail

hardware_bp = Blueprint("hardware", __name__)


@hardware_bp.route("/api/hardware/status")
def hardware_status():
    """Lets an ESP32-S3/ESP32-CAM (or a developer testing over Wi-Fi)
    confirm the Flask app is up and the risk model is loaded before it
    starts sending real audio/image data."""
    try:
        model_ready = bool(feature_service.get_business_types())
    except Exception:
        model_ready = False

    return jsonify({
        "status": "ok",
        "ready": model_ready,
        "message": (
            "Swayam Lakshmi backend is running and ready to receive data."
            if model_ready else
            "Backend is running, but the model/encoder failed to load — "
            "audio/image uploads will not be processable right now."
        ),
        "endpoints": {
            "audio": "POST /api/hardware/audio",
            "image": "POST /api/hardware/image",
        },
        "limits": {
            "max_audio_bytes": MAX_AUDIO_UPLOAD_BYTES,
            "max_image_bytes": MAX_IMAGE_UPLOAD_BYTES,
        },
    })


@hardware_bp.route("/api/hardware/audio", methods=["POST"])
def hardware_audio():
    """Accepts an audio clip captured by the INMP441 mic on the
    ESP32-S3.

    Request: multipart/form-data with
      - file:     the audio clip (required)
      - language: BCP-47 code (optional, default 'mr-IN')

    Response shape matches POST /api/speech (status: ok/incomplete,
    extracted_fields, missing_fields, validation_errors, transcript,
    and — once complete — record + risk_assessment).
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
        saved_path = save_hardware_upload(
            audio_file, HARDWARE_AUDIO_DIR, ALLOWED_AUDIO_EXTENSIONS, MAX_AUDIO_UPLOAD_BYTES
        )
    except ValueError as exc:
        return fail(str(exc), 400)

    try:
        transcript = transcribe_audio_file(saved_path, language=language)
    except SpeechServiceError as exc:
        return fail(exc.message, exc.status_code)
    finally:
        delete_file_quietly(saved_path)

    result = transaction_service.build_transaction_response(transcript, business_id)
    result["source"] = "esp32-s3-audio"
    result["transcript"] = transcript
    return jsonify(result)


@hardware_bp.route("/api/hardware/image", methods=["POST"])
def hardware_image():
    """Accepts a photo captured by the ESP32-CAM.

    Request: multipart/form-data with
      - file: the image (required)

    Response shape matches POST /api/ocr.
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
        saved_path = save_hardware_upload(
            image_file, HARDWARE_IMAGE_DIR, ALLOWED_IMAGE_EXTENSIONS, MAX_IMAGE_UPLOAD_BYTES
        )
    except ValueError as exc:
        return fail(str(exc), 400)

    try:
        ocr_text = extract_text_from_image(saved_path)
    except OCRServiceError as exc:
        return fail(exc.message, exc.status_code)
    finally:
        delete_file_quietly(saved_path)

    result = transaction_service.build_transaction_response(ocr_text, business_id)
    result["source"] = "esp32-cam-image"
    result["ocr_text"] = ocr_text
    return jsonify(result)