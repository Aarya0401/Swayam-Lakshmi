"""File and path utilities for Swayam Lakshmi.

Centralises every filesystem path the app depends on (model files, the
CSV ledger, upload staging) plus the low-level CSV read/write helpers
that used to live directly in app.py. Behaviour is unchanged from the
original app.py — only the location has moved.
"""
import functools
import json
import os
import tempfile
import threading
import time
import uuid

import gspread
from google.oauth2.service_account import Credentials
import pandas as pd

# Project root = one level up from utils/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MODEL_PATH = os.path.join(BASE_DIR, "business_risk_model.pkl")
ENCODER_PATH = os.path.join(BASE_DIR, "business_type_encoder.pkl")
DATA_FILE = os.path.join(BASE_DIR, "business_records.csv")
SEED_FILE = os.path.join(BASE_DIR, "business_records_seed.csv")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads_tmp")

HARDWARE_UPLOAD_ROOT = os.path.join(BASE_DIR, "uploads")
HARDWARE_AUDIO_DIR = os.path.join(HARDWARE_UPLOAD_ROOT, "audio")
HARDWARE_IMAGE_DIR = os.path.join(HARDWARE_UPLOAD_ROOT, "images")

MAX_AUDIO_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB — generous for a short INMP441 clip
MAX_IMAGE_UPLOAD_BYTES = 8 * 1024 * 1024   # 8 MB — generous for an ESP32-CAM JPEG frame

COLUMNS = [
    "business_id",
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

# One lock for every read-modify-write of the ledger. gunicorn runs 1 worker with 4 threads, so a threading lock is enough.
# (With several worker processes you would need a real database instead.)
_LEDGER_LOCK = threading.RLock()


def _replace_with_retry(src, dst, attempts=10):
    """os.replace, but on Windows a reader or an antivirus scan can hold the file for a moment (PermissionError): wait and retry."""
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.05 * (i + 1))


def _write_csv_atomic(df, path):
    """Write the CSV to a temp file in the same folder, then swap it in. A reader never sees a half-written file."""
    folder = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".ledger-", suffix=".tmp")
    os.close(fd)
    try:
        df.to_csv(tmp, index=False)
        _replace_with_retry(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


@functools.lru_cache(maxsize=1)
def _get_worksheet():
    """Return a cached gspread Worksheet when Google Sheets env vars are configured."""
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    if not creds_json or not sheet_id:
        return None
    info = json.loads(creds_json)
    client = gspread.service_account_from_dict(
        info,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    return client.open_by_key(sheet_id).sheet1

def _read_all_df():
    """Load the full ledger as a DataFrame from Google Sheets (or fallback CSV)."""
    try:
        ws = _get_worksheet()
        if ws is not None:
            rows = ws.get_all_records()
            if not rows:
                return pd.DataFrame(columns=COLUMNS)
            df = pd.DataFrame(rows)
            for col in COLUMNS:
                if col not in df.columns:
                    df[col] = ""
            df = df[COLUMNS]
            df["business_id"] = df["business_id"].astype(str).str.strip()
            return df
    except Exception as e:
        print(f"[Google Sheets Read Warning] Falling back to local CSV: {e}")

    ensure_data_file()
    try:
        return pd.read_csv(DATA_FILE, dtype={"business_id": str})
    except pd.errors.EmptyDataError:
        return pd.DataFrame(columns=COLUMNS)


def ensure_data_file():
    """Create business_records.csv with the correct header if it doesn't
    exist yet. Identical behaviour to the original app.py startup check."""
    with _LEDGER_LOCK:
        if not os.path.exists(DATA_FILE):
            _write_csv_atomic(pd.DataFrame(columns=COLUMNS), DATA_FILE)


def ensure_upload_dir():
    os.makedirs(UPLOAD_DIR, exist_ok=True)


def ensure_hardware_dirs():
    os.makedirs(HARDWARE_AUDIO_DIR, exist_ok=True)
    os.makedirs(HARDWARE_IMAGE_DIR, exist_ok=True)


def load_records(business_id=None):
    """Read stored business records as a DataFrame, scoped to one business if
    business_id is given."""
    df = _read_all_df()
    if business_id is not None:
        df = df[df["business_id"] == str(business_id).strip()].reset_index(drop=True)
    return df


def save_record(record):
    """Append one record to the local CSV (and Google Sheets when configured) and return just THAT
    business's records as a DataFrame. Safe when many requests arrive at the same moment."""
    ensure_data_file()
    with _LEDGER_LOCK:
        df = _read_all_df()
        df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
        _write_csv_atomic(df, DATA_FILE)

    try:
        ws = _get_worksheet()
        if ws is not None:
            row_values = [
                record.get(col, "").item() if hasattr(record.get(col, ""), "item") else record.get(col, "")
                for col in COLUMNS
            ]
            ws.append_row(row_values, value_input_option="RAW")
    except Exception as e:
        print(f"[Google Sheets Write Warning] Could not sync row: {e}")

    return df[df["business_id"] == str(record["business_id"]).strip()].reset_index(drop=True)


def reset_records(business_id):
    """Delete ONE business's records. Everyone else's rows are left untouched, locally and in Google Sheets."""
    target_id = str(business_id).strip()
    ensure_data_file()
    with _LEDGER_LOCK:
        df = _read_all_df()
        df = df[df["business_id"] != target_id].reset_index(drop=True)
        _write_csv_atomic(df, DATA_FILE)

    try:
        ws = _get_worksheet()
        if ws is not None:
            id_col = COLUMNS.index("business_id") + 1
            values = ws.col_values(id_col)                    # row 1 is the header
            rows = [i for i, v in enumerate(values, start=1) if i > 1 and str(v).strip() == target_id]
            # delete from the bottom up, one block of neighbouring rows at a time, so row numbers stay valid
            blocks, start, prev = [], None, None
            for r in rows:
                if start is None:
                    start = prev = r
                elif r == prev + 1:
                    prev = r
                else:
                    blocks.append((start, prev))
                    start = prev = r
            if start is not None:
                blocks.append((start, prev))
            for first, last in reversed(blocks):
                ws.delete_rows(first, last)
    except Exception as e:
        print(f"[Google Sheets Reset Warning] Could not sync reset: {e}")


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
    extension and size."""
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
