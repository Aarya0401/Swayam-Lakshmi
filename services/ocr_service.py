"""OCR extraction — now a fully working service used by both
POST /api/ocr (browser/manual-test) and POST /api/hardware/image
(ESP32-CAM). Extracts raw text from an image; the actual transaction
parsing happens downstream in services/transaction_service.py, which
this module never duplicates.
"""


class OCRServiceError(Exception):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def extract_text_from_image(image_path):
    """Run OCR on an image file and return the raw extracted text."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise OCRServiceError(
            "OCR requires 'pytesseract' + 'Pillow', and the tesseract-ocr "
            "binary installed on the server. Install with: "
            "pip install pytesseract Pillow — and apt-get install tesseract-ocr",
            status_code=500,
        ) from exc

    try:
        image = Image.open(image_path)
        text = pytesseract.image_to_string(image)
    except Exception as exc:
        raise OCRServiceError(
            f"Could not read text from image: {exc}", status_code=400
        ) from exc

    return text.strip()