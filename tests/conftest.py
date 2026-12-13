"""Keep every test away from the real ledger, uploads folders and Google Sheets.
This runs before any test imports the app, so importing `app` cannot create files in the project folder."""
import os
import tempfile

os.environ.setdefault("SL_DB", os.path.join(tempfile.mkdtemp(prefix="sl-botdb-"), "bot.sqlite3"))

try:
    from utils import file_utils
except Exception:          # the tests are being run outside the app repo (bot-only checkout)
    file_utils = None

if file_utils is not None:
    _tmp = tempfile.mkdtemp(prefix="sl-tests-")
    file_utils.DATA_FILE = os.path.join(_tmp, "records.csv")
    file_utils.UPLOAD_DIR = os.path.join(_tmp, "uploads_tmp")
    file_utils.HARDWARE_UPLOAD_ROOT = os.path.join(_tmp, "uploads")
    file_utils.HARDWARE_AUDIO_DIR = os.path.join(_tmp, "uploads", "audio")
    file_utils.HARDWARE_IMAGE_DIR = os.path.join(_tmp, "uploads", "images")
    file_utils._get_worksheet = lambda: None
