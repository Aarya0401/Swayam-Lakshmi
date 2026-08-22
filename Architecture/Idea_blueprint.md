###Swayam Lakshmi — Complete Blueprint

Input method 1 — Voice
Woman presses button
        ↓
Speaks transaction
        ↓
INMP441 microphone
        ↓
ESP32-S3
        ↓
Audio sent to Flask
        ↓
Speech-to-text
        ↓
Transaction extraction
        ↓
Database/CSV

------------------------------------------------------------------------------------

Example:

"I sold 10 candles for 500 rupees and spent 200 rupees on materials."

System converts it to:

Business Type: Candle Making
Quantity Produced: 10
Quantity Sold: 10
Selling Price: ₹50
Revenue: ₹500
Expenses: ₹200
Profit: ₹300

------------------------------------------------------------------------------------


Input method 2 — Camera

For women who already maintain handwritten records:

Handwritten notebook
        ↓
ESP32-CAM
        ↓
Photograph
        ↓
Flask
        ↓
OCR
        ↓
Extract transaction information
        ↓
Validate
        ↓
Save

Example :
Date       Sales    Expense
23/08      500      200
24/08      700      300

------------------------------------------------------------------------------------

2. AI/business-risk layer

current model uses:
business_type
quantity_produced
quantity_sold
quantity_unsold
selling_price
revenue
expenses
profit
profit_margin
unsold_rate

prepare_features() additionally creates:

revenue_change_pct
expense_change_pct
profit_change_pct
unsold_rate_change
profit_margin_change


---------------------------------------------------------------------------------

                  TRANSACTIONS
                       ↓
              Feature Engineering
                       ↓
              Existing RF Model
                       ↓
             ┌─────────┴─────────┐
             ↓                   ↓
          STABLE               AT RISK
             ↓                   ↓
       Normal dashboard       Warnings
                                 ↓
                          Recommendations
For example:
⚠ Expenses increased
⚠ Profit decreased
⚠ Unsold stock increased
⚠ Profit margin decreased

--------------------------------------------------------------------------------


3. Final system architecture


                         SWAYAM LAKSHMI
                              │
             ┌────────────────┴────────────────┐
             │                                 │
       PHYSICAL DEVICE                    WEB APPLICATION
             │                                 │
      ┌──────┴──────┐                    ┌─────┴─────┐
      │             │                    │           │
   ESP32-S3      ESP32-CAM             Flask       Frontend
      │             │                    │           │
      │             │                    │      Existing UI
      │             │                    │
   INMP441       Camera                  │
      │             │                    │
      ↓             ↓                    ↓
    Audio         Image             API Layer
      │             │                     │
      └──────┬──────┘                     │
             ↓                            │
          Wi-Fi ────-─────────────────────┘
                                          │
                       ┌──────────────────┼──────────────────┐
                       │                  │                  │
                       ↓                  ↓                  ↓
                 Speech-to-text         OCR          Transaction Parser
                       │                  │                  │
                       └──────────────────┼──────────────────┘
                                          ↓
                                  Transaction Validator
                                          ↓
                                    Data Storage
                                          ↓
                                  Feature Engineering
                                          ↓
                              Random Forest Model
                                          ↓
                                  Risk Assessment
                                          ↓
                              Warnings + Recommendations
                                          ↓
                                  Existing Dashboard

---------------------------------------------------------------------------------------------

Roadmap
PHASE 1 — Stabilize current application

Goal: Don't break what already works.

Backup current project.
Verify current Flask app.
Verify existing UI.
Verify existing CSV storage.
Verify existing Random Forest model.
Test existing risk assessment.
Fix any backend issues without touching UI.
Deliverable

Your existing dashboard works exactly as it does now.

PHASE 2 — Backend refactoring

Move logic from app.py into:

services/
routes/
utils/

without changing the frontend.

Deliverable

Same UI + cleaner backend.

PHASE 3 — Voice transaction pipeline 🎤

Build:

Audio
 ↓
Speech-to-text
 ↓
Transaction extraction
 ↓
Validation
 ↓
CSV
 ↓
Risk model

Initially, you can test using an uploaded audio file rather than the physical ESP32.

Deliverable

User can provide a voice transaction and it becomes structured data.

PHASE 4 — Camera/OCR 📷

Build:

Image
 ↓
OCR
 ↓
Transaction extraction
 ↓
Validation
 ↓
CSV

Again, initially test with an uploaded image.

Deliverable

Handwritten/printed transaction image → structured transaction.

PHASE 5 — Connect ESP32-S3
Button
 ↓
INMP441
 ↓
ESP32-S3
 ↓
Wi-Fi
 ↓
Flask
Deliverable

Real hardware → application.

PHASE 6 — Connect ESP32-CAM
ESP32-CAM
 ↓
Wi-Fi
 ↓
Flask
 ↓
OCR
Deliverable

Real camera → application.

PHASE 7 — Intelligence layer

Connect:

Transactions
     ↓
Feature Engineering
     ↓
Random Forest
     ↓
Risk
     ↓
Warnings
     ↓
Recommendations
Deliverable

The system doesn't just record transactions—it helps identify business problems.

PHASE 8 — Final integration

Final flow:

             USER
               │
       ┌───────┴────────┐
       ↓                ↓
    SPEAK             SCAN
       │                │
       ↓                ↓
 INMP441           ESP32-CAM
       │                │
       └───────┬────────┘
               ↓
             Wi-Fi
               ↓
          Flask Backend
               ↓
       ┌───────┴────────┐
       ↓                ↓
 Speech-to-text       OCR
       │                │
       └───────┬────────┘
               ↓
       Transaction Parser
               ↓
          Validation
               ↓
         CSV / Database
               ↓
       Feature Engineering
               ↓
       Random Forest Model
               ↓
         Risk Assessment
               ↓
      Warnings + Advice
               ↓
       Existing Dashboard