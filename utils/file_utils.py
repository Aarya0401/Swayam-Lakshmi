"""File and path utilities for Swayam Lakshmi.

Centralises every filesystem path the app depends on (model files, the
CSV ledger, upload staging) plus the low-level CSV read/write helpers
that used to live directly in app.py. Behaviour is unchanged from the
original app.py — only the location has moved.
"""
import os
import uuid

import pandas as pd

# Project root = one level up from utils/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MODEL_PATH = os.path.join(BASE_DIR, "business_risk_model.pkl")
ENCODER_PATH = os.path.join(BASE_DIR, "business_type_encoder.pkl")
DATA_FILE = os.path.join(BASE_DIR, "business_records.csv")
SEED_FILE = os.path.join(BASE_DIR, "business_records_seed.csv")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads_tmp")

# Dedicated staging areas for hardware (ESP32-S3 / ESP32-CAM) uploads,
# kept separate from the generic tmp dir used by the browser-facing
# /api/speech and /api/ocr test endpoints. Neither of these is under
# static/, so nothing saved here is ever web-reachable by URL — files
# are deleted again once each request finishes processing (see
# delete_file_quietly below), so "uploads/audio" and "uploads/images"
# only ever hold whatever is currently being processed.
HARDWARE_UPLOAD_ROOT = os.path.join(BASE_DIR, "uploads")
HARDWARE_AUDIO_DIR = os.path.join(HARDWARE_UPLOAD_ROOT, "audio")
HARDWARE_IMAGE_DIR = os.path.join(HARDWARE_UPLOAD_ROOT, "images")

MAX_AUDIO_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB — generous for a short INMP441 clip
MAX_IMAGE_UPLOAD_BYTES = 8 * 1024 * 1024   # 8 MB — generous for an ESP32-CAM JPEG frame

# Same schema as the original app.py COLUMNS constant.
COLUMNS = [
    "business_type",
    "quantity_produced",
    "quantity_sold",
    "quantity_unsold",
    "selling_price",
    "revenue",
    "expenses",
    "profit",
    "profit_margin",
    "unsold_rate",
]

ALLOWED_AUDIO_EXTENSIONS = {"wav", "mp3", "m4a", "ogg", "webm", "flac"}
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "bmp", "tiff"}


def ensure_data_file():
    """Create business_records.csv with the correct header if it doesn't
    exist yet. Identical behaviour to the original app.py startup check."""
    if not os.path.exists(DATA_FILE):
        pd.DataFrame(columns=COLUMNS).to_csv(DATA_FILE, index=False)


def ensure_upload_dir():
    os.makedirs(UPLOAD_DIR, exist_ok=True)


def ensure_hardware_dirs():
    os.makedirs(HARDWARE_AUDIO_DIR, exist_ok=True)
    os.makedirs(HARDWARE_IMAGE_DIR, exist_ok=True)


def load_records():
    """Read all stored business records. Identical to the original
    app.py load_records()."""
    ensure_data_file()
    return pd.read_csv(DATA_FILE)


def save_record(record):
    """Append one record to business_records.csv and return the full
    dataframe. Identical to the original app.py save_record()."""
    df = load_records()
    new_row = pd.DataFrame([record])
    df = pd.concat([df, new_row], ignore_index=True)
    df.to_csv(DATA_FILE, index=False)
    return df


def reset_records():
    """Wipe business_records.csv back to an empty sheet — same
    behaviour as the original /api/reset."""
    pd.DataFrame(columns=COLUMNS).to_csv(DATA_FILE, index=False)


def allowed_file(filename, allowed_extensions):
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_extensions


def save_upload_temp(file_storage, allowed_extensions):
    """Save an uploaded werkzeug FileStorage to a temp path under
    UPLOAD_DIR. Returns the saved path, or raises ValueError if the
    extension isn't in allowed_extensions."""
    ensure_upload_dir()
    filename = file_storage.filename or ""
    if not allowed_file(filename, allowed_extensions):
        raise ValueError(
            f"Unsupported file type for '{filename}'. Allowed: {sorted(allowed_extensions)}"
        )
    ext = filename.rsplit(".", 1)[1].lower()
    temp_name = f"{uuid.uuid4().hex}.{ext}"
    temp_path = os.path.join(UPLOAD_DIR, temp_name)
    file_storage.save(temp_path)
    return temp_path


def _file_storage_size(file_storage):
    """Determine an uploaded file's size by seeking the underlying
    stream, without reading the whole thing into memory first."""
    stream = file_storage.stream
    pos = stream.tell()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(pos)
    return size


def save_hardware_upload(file_storage, directory, allowed_extensions, max_size_bytes):
    """Save a device upload (ESP32-S3 audio / ESP32-CAM image) under a
    dedicated uploads/<kind>/ directory, after validating both file
    extension and size. Raises ValueError with a client-safe message
    on any validation failure — nothing is written to disk in that
    case, so an oversized/wrong-type upload never touches the
    filesystem."""
    filename = file_storage.filename or ""
    if not allowed_file(filename, allowed_extensions):
        raise ValueError(
            f"Unsupported file type for '{filename}'. Allowed: {sorted(allowed_extensions)}"
        )

    size = _file_storage_size(file_storage)
    if size == 0:
        raise ValueError("Uploaded file is empty.")
    if size > max_size_bytes:
        raise ValueError(
            f"File too large ({size} bytes). Maximum allowed is {max_size_bytes} bytes."
        )

    os.makedirs(directory, exist_ok=True)
    ext = filename.rsplit(".", 1)[1].lower()
    saved_name = f"{uuid.uuid4().hex}.{ext}"
    saved_path = os.path.join(directory, saved_name)
    file_storage.save(saved_path)
    return saved_path


def delete_file_quietly(path):
    """Best-effort delete that never raises — used to keep hardware
    uploads genuinely 'temporary': processed, then removed, so nothing
    lingers on disk longer than the request that needs it."""
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass