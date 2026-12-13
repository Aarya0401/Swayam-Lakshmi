# Swayam Lakshmi

A digital khata for home-run food businesses in Maharashtra. The owner records sales and expenses by typing, by voice
(web page, Telegram bot or ESP32 device) or by photographing a bill. The system gives a plain risk signal
(stable / watch / at risk) and a short note on what changed.

**Status:** research prototype. The risk model is trained on synthetic data. Treat its signal as a nudge, not financial advice.

## Run it on your laptop
    python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements-dev.txt
    python app.py                                            # http://127.0.0.1:8080
    # for an ESP32 on your Wi-Fi: HOST=0.0.0.0 PORT=5000 python app.py
Voice needs `ffmpeg` and OCR needs `tesseract-ocr` installed on the machine (the Dockerfile installs both).

## Test it
A step-by-step manual checklist (web page, bot, ESP32, Docker, Google Sheet) is in `TESTING.md`.
    SL_APP_DIR=. SL_DATA_CSV=data/swayam_lakshmi_final_data.csv python -m pytest -q      # expect: 151 passed
GitHub runs the same command on every push (`.github/workflows/tests.yml`).

## Deploy
The web app is the `Dockerfile` (Python 3.12, gunicorn). Settings it reads: `PORT`, and for Google Sheets
`GOOGLE_CREDENTIALS_JSON` + `GOOGLE_SHEET_ID`. Use only the pinned library versions in `requirements.txt`
(a saved model can break silently on other scikit-learn / xgboost versions).

## Telegram bot
    cp .env.example .env      # put the NEW bot token and the web app's address in .env
    pip install -r requirements-bot.txt
    python -m bot.telegram_app
Commands: `/start` (language, privacy question, business type), `/undo` (remove today's entry), `/report` (preview this week),
`/stop`, `/weeklynow [date]` (admin only, for testing), and `/delete` (erases everything about her, here and on the server, after a yes/no question).
Every evening it asks (Marathi/Hindi) what was made, sold, the price and the expenses, one question at a time. She answers by
voice note or text. On Sunday evening it saves the week and sends profit + risk. If the server was down on Sunday it retries every
morning and tells you (`SL_ADMIN_CHAT_ID`) if it is still failing. It needs an always-on host (`Dockerfile.bot`), not Cloud Run.

## ESP32-S3 voice device
See `firmware/`. Copy `secrets.h.example` to `secrets.h`, fill it in, use board package ESP32 **2.0.17**. Get the device's
business id with `python tools/make_business_id.py <phone> <6-digit PIN>`.

## Retrain the model
    python model/save_model.py
Evaluates on unseen businesses, saves a model only if it passes the safety gate, and installs it as
`business_risk_model.pkl`. Other scripts in `model/`: `generate_data.py` (rebuilds the CSVs exactly), `train_model.py`,
`compare_models.py`, `feature_importance.py`. After retraining, update `RISK_BANDS` in `services/risk_service.py` from
`models/model_meta_v2.json`.

## Folders
`routes/ services/ utils/` backend | `templates/ static/` web page | `bot/` Telegram bot | `ml/` training and evaluation code |
`model/` command-line scripts | `models/` trained files + report | `data/` synthetic weekly data | `reports/` findings for the paper |
`firmware/` ESP32 sketch | `tools/` helpers | `tests/` 151 tests | `docs/PROJECT_JOURNAL.md` the original build log.

## Settings (environment variables)
| Name | Default | Meaning |
|---|---|---|
| `PORT` | 8080 | web port (gunicorn in Docker uses it) |
| `GOOGLE_CREDENTIALS_JSON`, `GOOGLE_SHEET_ID` | unset | turn on Google Sheets storage |
| `SL_TRUSTED_PROXIES` | 1 on Cloud Run (auto), else 0 | proxies in front of the app, so rate limits see the real visitor address |
| `SL_RATE_GENERAL` / `SL_RATE_HEAVY` / `SL_RATE_MISSES` | 240 / 20 / 60 | per visitor: calls per minute / uploads per minute / lookups of unknown ids per 10 minutes |
| `TELEGRAM_BOT_TOKEN`, `SL_API_BASE`, `SL_DB`, `SL_ADMIN_CHAT_ID`, `SL_API_KEY` | see `.env.example` | the bot |

## Security and privacy notes
- Saves are locked and written atomically; a reset removes only that business's rows (in Google Sheets too), never the whole sheet.
- Rate limits slow down guessing of ids and PINs and floods of uploads. If the visitor address looks private (a proxy that is not
  configured) the limits switch themselves off rather than blocking everyone; check the log for "[rate limit] ... limits are OFF".
- A business is identified by a hash of phone number + 6-digit PIN. That is a shared secret, not a full login. Anyone who gets a copy
  of the ledger can try all 1,000,000 PINs offline for a known phone number, so protect the ledger itself and add a real login (OTP)
  before wide use.
- The web page and the bot ask for consent before storing anything, and each has a way to delete everything (the "clear my records"
  button; `/delete`). Have the consent wording reviewed by a lawyer and a native Marathi/Hindi speaker before launch.
- `business_id` may only contain letters, digits, spaces and `+ - _ ( ) .` (max 80). Google Sheets stores plain values only.
- Server-side voice recognition uses Google's free speech service (internet needed, audio leaves your server). The bot transcribes locally.
- Never commit `.env` or `secrets.h` (both are in `.gitignore`).
- Old records saved under a phone number: `python tools/migrate_legacy_ids.py --csv <ledger.csv> --phone <number> --pin <PIN>`.

## What the data can and cannot show
See `reports/PAPER_CORRECTIONS.md`. In short: the model reaches about the best score the noisy label allows, which mostly means it
has learned the label rule; predicting next week's risk does not work on this data; real validation needs Phase 2 data.
