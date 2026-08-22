# Swayam Lakshmi — HTML/CSS front end

This replaces the earlier Streamlit prototype with a Flask backend + plain
HTML/CSS/JS front end. The model, feature engineering, and CSV-based record
storage are unchanged from `app.py` (Streamlit version) — only the interface
changed.

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in Chrome (voice input needs Chrome or
Edge — see note below).

## What's inside

- `app.py` — Flask app. Loads `business_risk_model.pkl` /
  `business_type_encoder.pkl` once at startup, exposes:
  - `GET /api/business-types`
  - `GET /api/records`, `POST /api/records`
  - `GET /api/risk-assessment`
  - `POST /api/reset`
- `templates/index.html` — single-page app, one section per Streamlit page
  (Home, Record Activity, Dashboard, Risk Assessment, Support).
- `static/css/style.css` — the visual design (a ledger/khata-book theme).
- `static/js/app.js` — page navigation, form logic, dashboard charts
  (Chart.js), and the voice input.
- `business_records_seed.csv` — empty header row; a fresh
  `business_records.csv` is created next to it on first run (same as the
  Streamlit app did).

## Voice input — what it can and can't do

Voice input uses the browser's built-in **Web Speech API**
(`webkitSpeechRecognition`), the same engine behind Chrome's voice typing.
There's a language dropdown for Marathi (`mr-IN`), Hindi (`hi-IN`), and
Indian English (`en-IN`).

Honest limitation: this is a general-purpose speech engine, not one
fine-tuned on Maharashtrian regional dialects (Varhadi, Ahirani, Kolhapuri,
etc.). It handles standard spoken Marathi/Hindi reasonably well, but a strong
dialect, heavy code-mixing, or background noise can cause misheard words or
numbers — there isn't a free/open engine available today that specifically
targets those dialects. That's why:

- the transcript is shown before anything is filled in ("Fill fields from
  this ↓" is a separate, explicit step), and
- every auto-filled field stays a normal editable input, so a misheard
  number is a two-second fix, not a blocker.

If you later need materially better dialect coverage, the realistic upgrade
path is a paid cloud STT API with explicit dialect/accent tuning (e.g. Google
Cloud Speech-to-Text or Azure Speech with custom models) rather than the free
browser API — that's a backend change (send audio to a server endpoint)
rather than a front-end one.
