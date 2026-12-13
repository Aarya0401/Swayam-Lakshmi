import os


def _load_env(path=".env"):
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()

API_BASE = os.getenv("SL_API_BASE", "http://127.0.0.1:5000")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
API_KEY = os.getenv("SL_API_KEY", "")                       # optional; sent as X-API-Key if set
DB_PATH = os.getenv("SL_DB", "bot.sqlite3")
TZ = "Asia/Kolkata"
PROMPT_HOUR = int(os.getenv("SL_PROMPT_HOUR", "19"))      # daily question, 7 pm
REPORT_HOUR = int(os.getenv("SL_REPORT_HOUR", "20"))      # Sunday report, 8 pm
RETRY_HOUR = int(os.getenv("SL_RETRY_HOUR", "10"))        # every morning: resend last Sunday's report if it failed
ADMIN_CHAT_ID = os.getenv("SL_ADMIN_CHAT_ID", "")         # your own Telegram chat id: gets an alert when something breaks
ALERT_GAP_SECONDS = 600                                   # at most one alert every 10 minutes
WHISPER_MODEL = os.getenv("SL_WHISPER_MODEL", "small")
MAX_VALUE = 10_000_000                                    # reject absurd numbers
REPORT_WEEKDAY_PTB = 0                                    # python-telegram-bot: Sunday=0
