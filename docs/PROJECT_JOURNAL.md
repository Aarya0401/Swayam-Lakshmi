> **Historical journal.** Written before the December 2026 fixes. Out of date: it says the model is a Random Forest (it was XGBoost, and is now a calibrated logistic-regression pipeline), it says run `python app.py` on port 5000 (now `127.0.0.1:8080`), and it lists the sklearn warning as open (versions are now pinned). The current guide is `README.md`; the change list is `CHANGES.md`.

# Swayam Lakshmi — Project Journal & Setup Guide

This README is a running log of everything done to this project so
far, in order, plus what's left. It's written so that you (or anyone
picking this up later) can see not just *what* changed but *why*, and
what still needs doing before this is a finished, deployed system.

---

## What this project is

A digital "khata" (business ledger) for home-run food businesses in
Maharashtra. A business owner records daily/weekly activity (by hand,
voice, or a photo of a paper receipt) and a Random Forest model flags
early signs that the business pattern looks risky. Entry can happen
through the web UI, or eventually through physical hardware (an
ESP32-S3 with a mic for voice entry, an ESP32-CAM for photo entry).

## Current status, in one line

**Backend: fully built and tested. Frontend: untouched, working.
Hardware: firmware written, but not yet flashed to real hardware —
you're at the "software is ready, hardware bring-up is next" stage.**

---

## Step-by-step log

| Step | What we did | Why we did it | What's left to do |
|---|---|---|---|
| **1. Understood the existing project** | Inspected the original single-file `app.py`, the frontend (`index.html`/`style.css`/`app.js`), the trained model files (`business_risk_model.pkl`, `business_type_encoder.pkl`), and the seed/training CSVs — without changing anything yet. | Before restructuring or adding features, needed a clear, accurate picture of what already worked (a Streamlit-to-Flask ledger app with a working RandomForest risk model) so nothing got broken or duplicated later. | Nothing — this was a one-time analysis step. |
| **2. Split `app.py` into `services/`, `routes/`, `utils/`** | Moved all business logic (feature engineering, model prediction, CSV read/write, record math) out of the single `app.py` into dedicated modules, while keeping every existing endpoint's URL, method, and JSON response byte-for-byte identical. | A single-file Flask app becomes unmanageable once you add voice, OCR, and hardware endpoints on top. Splitting it now, *before* adding those features, meant each new feature could reuse the same core logic instead of copy-pasting it. | Nothing structural — this layout is meant to be the permanent shape of the backend. |
| **3. Built the voice transaction pipeline** | Added `services/speech_service.py` (audio → text, via Google's free STT through the `SpeechRecognition` package) and taught `services/transaction_service.py` to parse a transcript into business fields (business type, quantities, price, expenses) using keyword matching ported from the existing frontend voice-input JS. Exposed it as `POST /api/speech`. | The UI already had client-side voice input (browser Web Speech API); this gave the *server* the same capability, so audio recorded anywhere (not just in-browser) — including eventually from real hardware — could become a saved transaction. | **Needs internet access on the server** to actually reach Google's STT endpoint — this was never testable end-to-end in the sandbox used to build it (no outbound access to that specific API from there). The plumbing (validation, extraction, saving, error handling) is fully tested; only the live "audio in → text out" call itself is unverified. |
| **4. Built the OCR transaction pipeline** | Added `services/ocr_service.py` (image → text, via `pytesseract`/Tesseract) and wired it into the *same* transaction-extraction logic from step 3, via one shared function (`build_transaction_response`) so parsing logic exists in exactly one place. Exposed it as `POST /api/ocr`. | Lets someone photograph a handwritten/printed note instead of speaking or typing — and reusing the same extraction/validation/save/risk logic as voice meant zero duplicated code between the two pipelines. | Tested and fully working (real OCR, real extraction, real saves) — but only against clean, computer-generated test images. Never tested against a real handwritten note or a real paper receipt photo, which will be messier for OCR to read. |
| **5. Connected the risk model correctly, and made it more robust** | Moved feature engineering into `services/feature_service.py` and prediction into `services/risk_service.py` (same model, same encoder, same math — just relocated). Fixed a real bug in the process: the probability calculation assumed `model.predict_proba(...)[0][1]` was always "the at-risk probability" — now it looks up the actual class index from `model.classes_`, so it can't silently break if the model is ever retrained with classes in a different order. Added `risk_label` ("Stable"/"At Risk") to the response. | The old assumption (`[0][1]`) worked *by coincidence* because this particular model's classes happen to be sorted `[0, 1]` — it wasn't actually verified anywhere. That's exactly the kind of bug that stays invisible until a retrain silently flips it. | The model itself is still the original, untouched `business_risk_model.pkl` — no retraining has happened, on purpose. If it's ever retrained, this fix means the probability calculation won't need to change. |
| **6. Added plain-language recommendations** | Added a lookup in `services/recommendation_service.py` that turns each risk *warning* (e.g. "Expenses have increased.") into one plain business suggestion (e.g. "Review your recent expenses..."). Wired into the risk-assessment response as a new `recommendations` field — added, nothing removed, so it's backward compatible. | Warnings alone tell someone *that* something's wrong; a recommendation gives them a next step, without the assistant inventing financial, medical, or legal advice — it only reacts to warnings the model/data already produced. | Only 4 recommendations exist, matching the 4 warnings the risk service currently produces. If more warning types get added later, this lookup table needs a matching entry or that new warning silently gets no recommendation. |
| **7. Wrote the ESP32-S3 firmware** | Wrote a complete Arduino sketch for the ESP32-S3 (OLED status display, push-button trigger, INMP441 mic capture, Wi-Fi, upload to `POST /api/hardware/audio`) using the *exact* GPIO pins from your hardware diagram (button on GPIO 4, OLED on GPIO 8/9, mic on GPIO 15/16/17) — nothing invented. | This is what turns "a phone/browser can record voice" into "a standalone physical device can record voice," per the project brief. | **Not yet flashed to real hardware — this is the next thing to do.** The mic gain (`MIC_SHIFT_BITS`), OLED size/address, and Wi-Fi credentials/server IP are all placeholders that need to be set and tested against your actual board (see Setup below). |
| **8. Wrote the ESP32-CAM firmware** | Wrote a second, separate Arduino sketch for the ESP32-CAM (camera init using the standard AI-Thinker pin map, Wi-Fi, a tiny local web server that waits for a `/capture` command instead of using a physical button, upload to `POST /api/hardware/image`). | Per the brief, the ESP32-CAM is a separate board with no button of its own — the ESP32-S3 stays the primary control device, and the camera just waits to be told to take a photo. | **Also not yet flashed.** Also needs Wi-Fi credentials/server IP filled in, and needs *something* to actually call its `/capture` endpoint — right now that would be you (via browser/curl) for testing, until the ESP32-S3 side is extended to trigger it automatically. |
| **9. Full integration testing** | Ran all 3 software-only flows end-to-end for real, against the actual model and actual CSV storage: manual entry → CSV → features → Random Forest → risk; audio → speech-to-text → extraction → validation → CSV → risk; image → OCR → extraction → validation → CSV → risk. Also tested the Flask side of the two hardware endpoints directly (confirmed they reuse the exact same pipeline). Also specifically tested: missing/incomplete data, wrong file types, oversized files, and confirmed every existing API response and the frontend HTML/CSS/JS are byte-for-byte unchanged. | To have actual evidence — not just written code — that the whole system works together the way the architecture diagram says it should, and that nothing already working got broken along the way. | The two *physical* hardware flows (real ESP32-S3 → real Wi-Fi → Flask, and real ESP32-CAM → real Wi-Fi → Flask) are the one thing that could **not** be tested, since there's no physical hardware yet — only the Flask-side half of those flows has been verified. |

---

## Files changed / added, by category

**Original files — untouched:**
`templates/index.html`, `static/css/style.css`, `static/js/app.js`, `business_risk_model.pkl`, `business_type_encoder.pkl`, `business_records_seed.csv`

**Backend — rewritten from the original single `app.py`:**
`app.py` (now just wires everything together)

**Backend — new:**
- `services/feature_service.py`, `services/risk_service.py`, `services/transaction_service.py`, `services/speech_service.py`, `services/ocr_service.py`, `services/recommendation_service.py`
- `routes/transaction_routes.py`, `routes/risk_routes.py`, `routes/upload_routes.py`, `routes/hardware_routes.py`
- `utils/file_utils.py`, `utils/validators.py`, `utils/response_utils.py`

**Firmware — new (separate from the Flask project folder):**
- `swayam_lakshmi_esp32s3.ino`
- `swayam_lakshmi_esp32cam.ino`

---

## APIs

| Endpoint | Method | Purpose | Status |
|---|---|---|---|
| `/` | GET | Serves the web UI | Unchanged, working |
| `/api/business-types` | GET | List of known business types | Unchanged, working |
| `/api/records` | GET | All saved records | Unchanged, working |
| `/api/records` | POST | Save a manually-entered record | Unchanged, working |
| `/api/risk-assessment` | GET | Prediction + warnings + recommendations for the latest record | Same shape as before, **plus** `risk_label` and `recommendations` |
| `/api/reset` | POST | Wipe all saved records | Unchanged, working |
| `/api/speech` | POST | Voice transaction pipeline (audio file upload) | New, tested (STT call itself needs live internet to fully verify) |
| `/api/ocr` | POST | OCR transaction pipeline (image file upload) | New, fully tested |
| `/api/hardware/audio` | POST | Same as `/api/speech`, for the ESP32-S3 | New, Flask side tested; device side not yet |
| `/api/hardware/image` | POST | Same as `/api/ocr`, for the ESP32-CAM | New, Flask side tested; device side not yet |
| `/api/hardware/status` | GET | Readiness check for either device | New, tested |

---

## Hardware setup (what's built, what's not)

| Device | Role | Firmware status | Physical status |
|---|---|---|---|
| ESP32-S3 | Push-button voice recorder, OLED status display | Written, matches your exact pin diagram | **Not yet flashed/tested** |
| ESP32-CAM | Photo capture on command | Written, standard AI-Thinker camera pins | **Not yet flashed/tested** |

GPIO pins used (from your diagram — nothing invented):

| Function | Pin |
|---|---|
| Push Button | GPIO 4 |
| OLED SDA | GPIO 8 |
| OLED SCL | GPIO 9 |
| INMP441 SCK/BCLK | GPIO 15 |
| INMP441 WS/LRCLK | GPIO 16 |
| INMP441 SD | GPIO 17 |
| ESP32-CAM camera pins | Fixed AI-Thinker pinout (in the firmware file) |

---

## Commands to run the project

**1. Install Python dependencies:**
```bash
pip install -r requirements.txt
```

**2. Install system dependencies** (needed for voice + OCR):
```bash
# Debian/Ubuntu
sudo apt-get install ffmpeg tesseract-ocr

# macOS (Homebrew)
brew install ffmpeg tesseract
```

**3. Run the server:**
```bash
python app.py
```
This starts Flask on `http://0.0.0.0:5000` — reachable at `http://localhost:5000` from the same machine, or `http://<your-LAN-IP>:5000` from other devices (including, eventually, the ESP32 boards).

**4. Open the web UI:**
Go to `http://localhost:5000` in a browser.

**5. Test the new endpoints manually** (before hardware exists):
```bash
# Voice
curl -X POST http://localhost:5000/api/speech -F "file=@recording.wav" -F "language=mr-IN"

# OCR
curl -X POST http://localhost:5000/api/ocr -F "file=@receipt.jpg"

# Hardware readiness check
curl http://localhost:5000/api/hardware/status
```

---

## Remaining limitations

1. **No physical hardware tested yet.** Both `.ino` firmware files were written to match your exact hardware diagram and standard board pinouts, but neither has been compiled, flashed, or run against a real ESP32-S3 or ESP32-CAM — there's no toolchain or physical board available in the environment this was built in. Treat first flash as a bring-up step: check Serial output, confirm Wi-Fi connects, confirm the OLED shows the right text, confirm a test `/capture`/button-press actually uploads successfully.
2. **Voice pipeline needs a live internet connection on the server itself**, not just the browser — it calls Google's free STT API. This was never fully verified end-to-end (only the surrounding logic was) because that specific outbound connection wasn't available while building this.
3. **OCR is only tested against clean, computer-generated images.** Real handwritten notes or photographed paper receipts (lighting, handwriting, skew) will likely need more testing and possibly image pre-processing to read reliably.
4. **The Random Forest model is untouched and untuned** — same file, same training data, same features as when this project started. Its accuracy is whatever it already was; nothing done here changed its predictions, only how safely the code reads them.
5. **The recommendation list only covers the 4 existing warning types.** If more warning types get added to `risk_service.py` later, `recommendation_service.py`'s lookup table needs a matching new entry, or that warning will silently get no recommendation.
6. **No authentication on any endpoint**, including the destructive `/api/reset`. Fine for local/prototype use; would need addressing before any real public deployment.
7. **sklearn version mismatch warning**: the model was pickled under a newer scikit-learn version than what's been used to test it here. It still loads and predicts correctly, but `requirements.txt` doesn't pin an exact scikit-learn version, so this is worth locking down before deployment to avoid it breaking silently on a different machine.