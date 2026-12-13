# Manual test guide (run on your own computer)

Tick each box. After each step the line "Expect:" says what a pass looks like. If something differs, stop and send me the step number,
the exact message and a screenshot.

## Part 0: set up once (15 minutes)
- [ ] **Python 3.12** from python.org. Check: `python --version` shows 3.12.x. (3.11 will not work: the pinned libraries need 3.12.)
- [ ] Unzip, open a terminal inside the `swayam-lakshmi` folder.
- [ ] Create the environment and install:
  - Windows PowerShell: `py -3.12 -m venv .venv`, then `.venv\Scripts\Activate.ps1` (if blocked: `Set-ExecutionPolicy -Scope Process Bypass`), then `pip install -r requirements-dev.txt`
  - Mac/Linux: `python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
- [ ] Run the automated tests.
  - PowerShell: `$env:SL_APP_DIR="."; $env:SL_DATA_CSV="data/swayam_lakshmi_final_data.csv"; python -m pytest -q`
  - Mac/Linux: `SL_APP_DIR=. SL_DATA_CSV=data/swayam_lakshmi_final_data.csv python -m pytest -q`
  - Expect: `151 passed` (a few fewer "passed" and some "skipped" if Node.js is not installed; that is fine).

## Part 1: web page (20 minutes)
Start it: `python app.py`, then open **http://127.0.0.1:8080** in Chrome. Keep the terminal open.
- [ ] **1.1 Login.** The page asks for a phone number, then a 6-digit PIN, then shows a privacy question. Use phone `9876543210`, PIN `123456`, press OK.
  Expect: the home page opens.
- [ ] **1.2 Mistakes are caught.** Open a Private/Incognito window. Type phone `123`: it complains. Type a good phone, then PIN `12345`: it complains and asks only the PIN again. Then give a good PIN and press **Cancel** on the privacy question: it asks the phone number again, nothing is saved.
- [ ] **1.3 Nothing private is stored.** In the normal window press F12, Application, Local Storage, `http://127.0.0.1:8080`. Expect: one key `swayamLakshmiBusinessId` whose value starts with `u_` and is 66 characters. Your phone number and PIN appear nowhere.
- [ ] **1.4 No repeat questions.** Refresh the page. Expect: no prompts.
- [ ] **1.5 Sample businesses.** On the Home tab, under "No entries yet", use the three sample-business buttons, and after each open the Risk tab.
  Expect: steady business about 13% in the green zone; "costs creeping up" about 49% in the yellow zone; "sales falling" about 56% in the red zone. The marker sits inside the matching colour, the status text is in Marathi, and the Dashboard shows 6 rows.
- [ ] **1.6 Your own entries.** Record tab: Papad, produced 30, sold 25, price 100, expenses 1800, save. Save a second one: produced 30, sold 15, price 100, expenses 2400.
  Expect: the Risk tab shows at least two notices (profit decreased, expenses increased) and a higher risk than before.
- [ ] **1.7 Voice in the browser (Chrome, needs internet): guided entry.** On the Record tab choose the business type in the dropdown first. Press **Start guided voice entry** and allow the microphone. The page asks four questions, one at a time (made, sold, price, expenses). Just say the number each time, for example "twenty", "fifteen", "hundred", "thousand" (or the digits, or Marathi/Hindi words).
  Expect: after each answer the box shows "Heard: ... -> number", the number appears in the form, and the next question follows by itself. At the end: "Done! Check the numbers below, then save." If it does not understand, it asks again (up to 3 times). Buttons: Say again, Skip, Stop. Check every number before saving.
- [ ] **1.8 Delete.** Press "clear my records", confirm. Expect: the Dashboard is empty and nothing crashes.
- [ ] **1.9 Same login, other device.** Delete the Local Storage key (F12), refresh, log in with the same phone and PIN: your records are back (if you did not delete them in 1.8). Log in again with a different PIN: it is empty.
- [ ] **1.10 Safety check.** Open `http://127.0.0.1:8080/api/records?business_id==IMPORTDATA(1)`. Expect: a red error message ("business_id may only contain...").
- [ ] **1.11 The ledger.** Open `business_records.csv` in the project folder: the business_id column holds `u_...` codes, no phone numbers.

## Part 2: Telegram bot (30 minutes)
- [ ] **2.1 Make a new bot.** In Telegram open @BotFather, send `/newbot` (or `/revoke` the old one), copy the new token. Find your own chat id: message @userinfobot.
- [ ] **2.2 Settings.** Copy `.env.example` to `.env` (Windows: `copy .env.example .env`) and fill in:
  `TELEGRAM_BOT_TOKEN=<new token>`, `SL_API_BASE=http://127.0.0.1:8080`, `SL_ADMIN_CHAT_ID=<your chat id>`.
- [ ] **2.3 Install.** `pip install -r requirements-bot.txt`. The first voice note downloads a speech model (about 460 MB). On a slow PC add `SL_WHISPER_MODEL=base` to `.env`.
- [ ] **2.4 Start both programs.** Terminal 1: `python app.py` (the web app from Part 1). Terminal 2 (same folder, environment active): `python -m bot.telegram_app`. Keep your PC awake.
- [ ] **2.5 Setup.** In Telegram open your bot. Send `/start`, then `1` (Marathi). Expect: a privacy message, then answer `1`; then business type `3`. Expect: a welcome and the first question "आज किती नग बनवले?".
- [ ] **2.6 Answer by text.** Send `30`, `25`, `100`, `1800`. Expect: "नोंद झाली: विकले 25, खर्च ₹1800".
- [ ] **2.7 Undo.** Send `/undo`. Expect: "आजची नोंद काढली" and the first question again. Answer the four numbers again.
- [ ] **2.8 Voice note.** Send any message to start an entry, and when asked a question, answer it with a voice note ("तीस"). Expect: a line starting with 🎤 showing what it heard, then the next question. Try the other answers by voice too; repeat in Hindi after sending `/start` and choosing `2`.
- [ ] **2.9 Preview.** Send `/report`. Expect: this week's sales, expenses, profit.
- [ ] **2.10 First weekly report.** Send `/weeklynow` (only your admin chat can). Expect: the report plus "पहिला आठवडा नोंदवला...". (One record cannot be judged yet.)
- [ ] **2.11 Second week and risk.** Send any message, answer with worse numbers (produced 30, sold 10, price 100, expenses 2600). Then send `/weeklynow` with TOMORROW's date, e.g. `/weeklynow 2026-12-11`. Expect: "स्थिती: ..." with a risk status and the notices in Marathi (profit decreased, expenses increased).
- [ ] **2.12 Server down.** Stop the web app (Ctrl+C in terminal 1). Send `/weeklynow 2026-12-12`. Expect: "तपासणी आत्ता होऊ शकली नाही... तुमची नोंद सुरक्षित आहे". Start the web app again.
- [ ] **2.13 Delete.** Send `/delete`, then `1`. Expect: "तुमचा सर्व डेटा काढला". Check `business_records.csv`: no `tg_` rows remain for you.
- [ ] **2.14 Privacy refusal.** Send `/start`, `1`, then `2` to the privacy question. Expect: it says nothing was stored.

## Part 3: ESP32-S3 device (60 minutes, only if your board is ready)
- [ ] **3.1 Arduino IDE.** Install it. Boards Manager: "esp32 by Espressif Systems", **version 2.0.17** (not 3.x). Library Manager: "Adafruit GFX Library" and "Adafruit SSD1306". Board: ESP32S3 Dev Module (turn PSRAM on if your board has it).
- [ ] **3.2 Settings file.** In the `firmware` folder copy `secrets.h.example` to `secrets.h`. Fill in your **2.4 GHz** Wi-Fi name and password, `SERVER_HOST` = your PC's address on the Wi-Fi (Windows: `ipconfig`, the IPv4 line), `SERVER_PORT = 5000`.
- [ ] **3.3 Business id.** Run `python tools/make_business_id.py 9876543210 123456` and paste the result (starts with `u_`) into `BUSINESS_ID`.
- [ ] **3.4 Start the web app for the device.** Stop the old one, then PowerShell: `$env:HOST="0.0.0.0"; $env:PORT="5000"; python app.py` (Mac/Linux: `HOST=0.0.0.0 PORT=5000 python app.py`). Allow Python through the firewall when Windows asks (private networks).
- [ ] **3.5 Reach it from a phone.** On a phone on the same Wi-Fi open `http://<PC address>:5000/api/hardware/status`. Expect: `"ready": true`.
- [ ] **3.6 Upload the sketch.** Open `firmware/swayam_lakshmi_esp32s3.ino`, Upload, open Serial Monitor at 115200. Expect: Wi-Fi connected, OLED shows System Ready. If it does not compile, send me the first red error.
- [ ] **3.7 Record.** Press the button and, within 5 seconds, say: "papad, 30 banavle, 25 vikle, kimmat 100, kharch 1800". Expect on the OLED: SAVED (and a status after two entries). "NOT SAVED / Say type + 4 numbers" means it heard only part: speak faster or say less. "Could not hear you" means the microphone is too quiet: change `MIC_SHIFT_BITS` from 14 to 13 and upload again.
- [ ] **3.8 See it on the web page.** Log in with the same phone and PIN: the device's entry is in your Records. (The PC needs internet: the voice goes to Google.)

## Part 4: optional
- [ ] **Docker.** `docker build -t swayam .` then `docker run -p 8080:8080 -e PORT=8080 swayam`, open http://127.0.0.1:8080. Expect the same page.
- [ ] **Google Sheet.** Make a sheet, put this header in row 1: `business_id,business_type,quantity_produced,quantity_sold,quantity_unsold,selling_price,revenue,expenses,profit,profit_margin,unsold_rate`. Share it with your service account's email, set `GOOGLE_CREDENTIALS_JSON` (the JSON text) and `GOOGLE_SHEET_ID`, restart the app, save two records for two different logins, then "clear my records" for one. Expect: only that login's rows disappear from the sheet and the other's stay.

## If something fails
Send me: the step number, the exact message on screen, the last 20 lines of the terminal, and (for the device) the Serial Monitor text.
