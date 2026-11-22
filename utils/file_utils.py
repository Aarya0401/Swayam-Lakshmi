import os
import csv
import json
import functools
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(BASE_DIR, "business_records.csv")
MODEL_PATH = os.path.join(BASE_DIR, "business_risk_model.pkl")
ENCODER_PATH = os.path.join(BASE_DIR, "business_type_encoder.pkl")  # <-- ADD THIS LINE HERE
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads_tmp")
HARDWARE_AUDIO_DIR = os.path.join(BASE_DIR, "uploads", "audio")
HARDWARE_IMAGE_DIR = os.path.join(BASE_DIR, "uploads", "images")

CSV_HEADERS = [
    "timestamp",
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


@functools.lru_cache(maxsize=1)
def _get_worksheet():
    """Return a cached gspread Worksheet when Google Sheets env vars are configured."""
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    if not creds_json or not sheet_id:
        return None
    scopes = ["https://googleapis.com"]
    creds = Credentials.from_service_account_info(json.loads(creds_json), scopes=scopes)
    client = gspread.authorize(creds)
    return client.open_by_key(sheet_id).sheet1


def ensure_data_file() -> None:
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
            writer.writeheader()


def ensure_upload_dir() -> None:
    os.makedirs(UPLOAD_DIR, exist_ok=True)


def ensure_hardware_dirs() -> None:
    os.makedirs(HARDWARE_AUDIO_DIR, exist_ok=True)
    os.makedirs(HARDWARE_IMAGE_DIR, exist_ok=True)


def delete_file_quietly(filepath: str) -> None:
    try:
        if filepath and os.path.exists(filepath):
            os.remove(filepath)
    except OSError:
        pass


def load_records(business_id: str) -> list:
    target_id = str(business_id).strip()

    # 1. Try reading from Google Sheets first so history persists across restarts
    try:
        ws = _get_worksheet()
        if ws is not None:
            all_rows = ws.get_all_records()
            return [
                row
                for row in all_rows
                if str(row.get("business_id", "")).strip() == target_id
            ]
    except Exception as e:
        print(f"[Google Sheets Read Warning] Falling back to local CSV: {e}")

    # 2. Fallback to local CSV
    ensure_data_file()
    records = []
    with open(DATA_FILE, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if str(row.get("business_id", "")).strip() == target_id:
                records.append(row)
    return records


def save_record(record: dict) -> dict:
    ensure_data_file()
    row = {col: record.get(col, "") for col in CSV_HEADERS}
    if not row["timestamp"]:
        row["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Save locally to CSV
    with open(DATA_FILE, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writerow(row)

    # 2. Append permanently to Google Sheets
    try:
        ws = _get_worksheet()
        if ws is not None:
            ws.append_row(
                [row[col] for col in CSV_HEADERS],
                value_input_option="USER_ENTERED",
            )
    except Exception as e:
        print(f"[Google Sheets Write Warning] Could not sync row: {e}")

    return row
