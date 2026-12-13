# Changes (December 2026)

## Security
- **Google Sheets formula injection**: `utils/file_utils.py` wrote with `USER_ENTERED`, so a business id like `=IMPORTDATA(...)` could run as a
  formula and send the shared ledger out. Now `RAW` (plain values).
- **business_id guard** in `app.py`: letters, digits, spaces and `+ - _ ( ) .` only, max 80, checked on every `/api/` request.
- **Phone number no longer the business id**: the page asks for phone + 6-digit PIN and uses `u_` + SHA-256 of both. No phone number is kept
  in the browser or the ledger. (`static/js/app.js`, `static/js/i18n.js`, `tools/make_business_id.py`)
- **HTML escaping** of server text in the records table (`static/js/app.js`).
- **Debug mode off** by default in `app.py` (it exposed a remote code console on 0.0.0.0).
- Wi-Fi password removed from the firmware (now `secrets.h`, git-ignored). Telegram token only in `.env`.

## Crashes and bugs
- `routes/transaction_routes.py`: a JSON body that is a list or `null` returned 500; now 400.
- Firmware showed "Upload OK" when nothing was saved; now SAVED / NOT SAVED, and a Wi-Fi failure at boot no longer locks the device.
- Dockerfile moved from Python 3.11 to 3.12: several pinned libraries (numpy 2.5, scipy 1.18, xgboost 3.4) have no 3.11 build.

## Model
- New model `business_risk_model.pkl`: logistic-regression pipeline with input clipping, trained on features computed exactly like the app,
  chosen by a deployment gate (never lowers risk as profit collapses; beats both trivial strategies on expected cost).
- `services/risk_service.py`: bands now stable < 0.29, watch 0.29-0.5, at risk >= 0.5; the 0/1 label agrees with the band.
- `static/css/style.css`: gauge zones 29% / 21% / 50% to match the bands.
- `model/*.py` rewritten to use unseen-business evaluation; `ml/` holds the shared code.

## New
- `bot/` Telegram bot (Marathi/Hindi, voice or text, weekly profit + risk), `Dockerfile.bot`.
- `firmware/` improved ESP32-S3 sketch. `reports/` findings for the paper. `tests/` 62 tests. `.github/workflows/tests.yml`.
- `requirements*.txt` pinned and split (web, bot, dev); `.gitignore` / `.dockerignore` restored with their leading dots.

## Unchanged on purpose
`model/generate_data.py` (it reproduces your CSVs exactly), `templates/index.html`, `static/js/chart.umd.js`, `static/img/home-hero.png`,
`routes/{demo,hardware,risk,upload}_routes.py`, and the services other than `risk_service.py`.

## Round 2
- **Lost records fixed** (`utils/file_utils.py`): 60 simultaneous saves used to store 1 row and crash 58 requests (`EmptyDataError`). Saves are now locked and
  written atomically, an empty file counts as "no records", and a Google Sheets reset deletes only that business's rows instead of clearing the sheet.
- **Rate limits** (`utils/rate_limit.py`, `app.py`): per-visitor limits on all calls, on uploads, and on lookups of ids that do not exist (the way PINs would
  be guessed). They switch themselves off when the visitor address looks private, so a missing proxy setting cannot lock everyone out.
- **Bot**: privacy question before anything is stored; `/undo`; `/delete` (server and local); no repeat prompt after she answered; Sunday report retried each
  morning after an outage; alerts to `SL_ADMIN_CHAT_ID`; `/report` or `/undo` before setup no longer crashes.
- **Web page**: consent screen in Marathi, Hindi and English before the first login is saved.
- `tools/migrate_legacy_ids.py` moves old phone-number records to the new id (backup first, dry-run available).
- Tests: 62 -> 104. Tests no longer create files in the project folder.
- Not changed on purpose: server-side speech recognition still uses Google's free service.
