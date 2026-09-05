## Hardware + Application Blueprint

## 1. Project Goal

Swayam Lakshmi is a low-cost business-recording and business-risk
assistant for women running small/micro businesses.

The device should allow a user to record business information without
manually typing everything into a computer.

There are two main input methods:

1.  **Voice transaction**
    -   User presses a button.
    -   User speaks the transaction.
    -   INMP441 captures the voice.
    -   ESP32-S3 sends the audio to the Flask application.
    -   Python converts speech to text.
    -   The application extracts transaction information.
    -   The transaction is saved.
    -   The Random Forest model assesses business risk.
2.  **Camera / handwritten record**
    -   ESP32-CAM captures an image of a handwritten/printed
        transaction.
    -   Image is sent to the Flask application.
    -   OCR extracts the text.
    -   The application converts the extracted text into structured
        transaction data.
    -   The transaction is saved.
    -   The Random Forest model assesses business risk.

The final system should produce a real, working result from the physical
hardware through the Python/Flask application.

------------------------------------------------------------------------

# 2. Final System Blueprint

``` text
                         SWAYAM LAKSHMI
                              |
                +-------------+-------------+
                |                           |
          PHYSICAL DEVICE              WEB APPLICATION
                |                           |
        +-------+-------+              +----+----+
        |               |              |         |
     ESP32-S3        ESP32-CAM       Flask     Frontend
        |               |              |         |
   +----+----+          |              |    Existing UI
   |    |    |          |              |
Button OLED INMP441   Camera           API Layer
   |    |    |          |              |
   |    |    +----------+--------------+
   |    |                Wi-Fi
   |    |                 |
   |    |                 v
   |    |        +--------------------+
   |    |        | Processing Layer   |
   |    |        |                    |
   |    |        | Speech-to-Text     |
   |    |        | OCR                |
   |    |        | Transaction Parser |
   |    |        +---------+----------+
   |    |                  |
   |    |                  v
   |    |           Transaction Data
   |    |                  |
   |    |                  v
   |    |             CSV / Database
   |    |                  |
   |    |                  v
   |    |          Feature Engineering
   |    |                  |
   |    |                  v
   |    |         Random Forest Model
   |    |                  |
   |    |                  v
   |    |          Risk Assessment
   |    |                  |
   |    |                  v
   |    |       Warnings + Recommendations
   |    |                  |
   |    +------------------+
   |                       |
   +-----------------------+
                           v
                    Existing Dashboard
```

------------------------------------------------------------------------

# 3. Hardware Responsibilities

## ESP32-S3 --- Main Controller

The ESP32-S3 is the main device controller.

It handles:

-   Push button
-   OLED display
-   INMP441 microphone
-   Wi-Fi connection
-   Recording control
-   Sending audio to the Flask server
-   Receiving server responses
-   Showing status on the OLED

It should **not** perform the heavy AI/ML work.

The ESP32-S3 is mainly responsible for:

``` text
INPUT -> CAPTURE -> SEND -> RECEIVE RESULT -> DISPLAY
```

------------------------------------------------------------------------

## INMP441 --- Microphone

The INMP441 is the physical microphone.

Important:

-   It is a real hardware component.
-   It is a diagramming component in Cirkit Designer.
-   It does not need to work in the Cirkit Designer simulation.
-   It will work when physically connected to the ESP32-S3.

Its job:

``` text
User speaks
     |
     v
INMP441
     |
     v
Digital audio
     |
     v
ESP32-S3
```

------------------------------------------------------------------------

## Button

The button starts a voice transaction.

Example:

``` text
Button pressed
      |
      v
OLED: "Listening..."
      |
      v
Microphone records
```

There is no need for a second button only for the camera unless we later
decide that the user interface needs one.

------------------------------------------------------------------------

## OLED

The OLED gives immediate feedback to the user.

Example states:

``` text
PROJECT LAKSHMI
System Ready
Press button
```

Then:

``` text
PROJECT LAKSHMI
Listening...
Speak now
```

Then:

``` text
PROJECT LAKSHMI
Processing...
Please wait
```

Then:

``` text
PROJECT LAKSHMI
Transaction saved
```

------------------------------------------------------------------------

## ESP32-CAM

ESP32-CAM is a separate board.

Its job:

``` text
Capture image
     |
     v
Send image over Wi-Fi
     |
     v
Flask application
```

The ESP32-CAM is not responsible for OCR or business-risk prediction.

------------------------------------------------------------------------

# 4. Power Architecture

For the current Cirkit Designer diagram, the solar cell represents the
future power concept.

Conceptual final hardware:

``` text
Solar Panel
     |
     v
Charge Controller
     |
     v
Rechargeable Battery
     |
     v
Voltage Regulation
     |
     +-----------> ESP32-S3
     |
     +-----------> ESP32-CAM
```

For the current Cirkit Designer prototype, if a
battery/charge-controller component is unavailable, use the available 5V
DC power supply only as a **power representation for the electronics**.

Do not connect a 9V or 12V source directly to the ESP32.

The physical final power circuit should use appropriate regulation and
protection.

------------------------------------------------------------------------

# 5. Application Architecture

The current Flask application already contains the core business-risk
system.

Current important files include:

``` text
app.py
business_risk_model.pkl
business_type_encoder.pkl
business_records.csv
business_records_seed.csv
requirements.txt
data/
model/
static/
templates/
```

The existing system already performs:

-   Transaction storage
-   Revenue calculation
-   Expense calculation
-   Profit calculation
-   Profit-margin calculation
-   Unsold-rate calculation
-   Feature engineering
-   Random Forest prediction
-   Risk probability
-   Business warnings
-   Dashboard API communication

The new hardware system should be added around this existing foundation
rather than replacing it.

------------------------------------------------------------------------

# 6. Recommended Final Software Structure

``` text
SWAYAM-LAKSHMI/
|
+-- app.py
+-- config.py
+-- requirements.txt
+-- README.md
|
+-- data/
|   +-- business_records.csv
|   +-- business_records_seed.csv
|   +-- swayam_lakshmi_final_data.csv
|   +-- swayam_lakshmi_final_model_data.csv
|
+-- models/
|   +-- business_risk_model.pkl
|   +-- business_type_encoder.pkl
|
+-- model/
|   +-- train_model.py
|   +-- save_model.py
|   +-- compare_models.py
|   +-- feature_importance.py
|
+-- services/
|   +-- speech_service.py
|   +-- ocr_service.py
|   +-- transaction_service.py
|   +-- feature_service.py
|   +-- risk_service.py
|   +-- recommendation_service.py
|
+-- routes/
|   +-- transaction_routes.py
|   +-- hardware_routes.py
|   +-- risk_routes.py
|   +-- upload_routes.py
|
+-- utils/
|   +-- validators.py
|   +-- file_utils.py
|   +-- response_utils.py
|
+-- hardware/
|   +-- esp32_s3/
|   |   +-- esp32_s3.ino
|   |
|   +-- esp32_cam/
|       +-- esp32_cam.ino
|
+-- uploads/
|   +-- audio/
|   +-- images/
|
+-- templates/
|   +-- existing HTML files
|
+-- static/
    +-- css/
    +-- js/
```

The existing UI should be preserved.

New functionality should be integrated into the existing UI instead of
replacing its design.

------------------------------------------------------------------------

# 7. Real End-to-End Voice Flow

This is the most important flow to make work first.

## Step 1 --- User presses the button

Physical device:

``` text
Button
  |
  v
ESP32-S3
```

OLED:

``` text
PROJECT LAKSHMI
Listening...
Speak now
```

------------------------------------------------------------------------

## Step 2 --- User speaks

Example:

> "I sold 10 candles for 500 rupees and spent 200 rupees on materials."

INMP441 captures the audio.

``` text
User voice
   |
   v
INMP441
   |
   v
ESP32-S3
```

------------------------------------------------------------------------

## Step 3 --- ESP32-S3 sends audio

ESP32-S3 connects to the same Wi-Fi network as the computer/server.

It sends the audio to:

``` text
POST /api/hardware/audio
```

The Flask application receives the file.

------------------------------------------------------------------------

## Step 4 --- Flask processes audio

``` text
Flask
  |
  v
speech_service.py
  |
  v
Speech-to-text
  |
  v
"I sold 10 candles for 500 rupees and spent
200 rupees on materials."
```

------------------------------------------------------------------------

## Step 5 --- Transaction parser

The transaction service converts the sentence into structured
information.

Example:

``` text
business_type       = candle making
quantity_sold       = 10
selling_price       = 50
revenue             = 500
expenses            = 200
```

If the system knows the quantity produced, it can calculate unsold
quantity.

------------------------------------------------------------------------

# 8. Transaction Calculation

The application should calculate values rather than asking the user to
provide everything.

``` text
Revenue
= quantity_sold × selling_price
```

Example:

``` text
10 × ₹50 = ₹500
```

Profit:

``` text
Profit
= Revenue - Expenses

= ₹500 - ₹200

= ₹300
```

Profit margin:

``` text
Profit Margin
= (Profit / Revenue) × 100

= (300 / 500) × 100

= 60%
```

Unsold quantity:

``` text
Unsold
= Quantity Produced - Quantity Sold
```

Unsold rate:

``` text
Unsold Rate
= (Unsold / Quantity Produced) × 100
```

These calculations should remain consistent with the existing
application.

------------------------------------------------------------------------

# 9. Save Transaction

The structured transaction is saved into:

``` text
business_records.csv
```

Example:

``` text
business_type,quantity_produced,quantity_sold,
quantity_unsold,selling_price,revenue,expenses,
profit,profit_margin,unsold_rate
```

The system should preserve the existing CSV-based workflow during the
prototype stage.

------------------------------------------------------------------------

# 10. Risk Prediction

After saving the transaction:

``` text
Transaction
     |
     v
Feature Engineering
     |
     v
Random Forest
     |
     v
Prediction
```

Existing model features include the transaction features plus changes
calculated from previous records.

Examples:

``` text
revenue_change_pct
expense_change_pct
profit_change_pct
unsold_rate_change
profit_margin_change
```

The model returns:

``` text
prediction
probability
```

Where the current application interprets:

``` text
0 = Stable
1 = At Risk
```

The implementation should verify the model's actual class labels instead
of assuming a class index.

------------------------------------------------------------------------

# 11. Warnings

The existing application already checks changes between the latest and
previous records.

Possible warnings:

``` text
Profit has decreased.
Expenses have increased.
Unsold stock has increased.
Profit margin has decreased.
```

These should remain part of the final system.

------------------------------------------------------------------------

# 12. Recommendations

The system can convert warnings into simple actions.

Example:

``` text
Warning:
Expenses have increased.

Recommendation:
Review recent expenses and identify unnecessary costs.
```

Another:

``` text
Warning:
Unsold stock has increased.

Recommendation:
Consider reducing production or improving sales of existing stock.
```

The recommendations should be understandable to a non-technical user.

------------------------------------------------------------------------

# 13. Real End-to-End Camera Flow

The camera flow is separate from the voice flow.

``` text
Handwritten record
       |
       v
ESP32-CAM
       |
       v
Image capture
       |
       v
Wi-Fi
       |
       v
POST /api/hardware/image
       |
       v
Flask
       |
       v
OCR
       |
       v
Extracted text
       |
       v
Transaction parser
       |
       v
Validation
       |
       v
CSV
       |
       v
Risk prediction
```

------------------------------------------------------------------------

# 14. Camera Example

Suppose the user has a handwritten record:

``` text
Sales = 800
Expense = 300
Quantity Sold = 16
Price = 50
```

ESP32-CAM captures it.

OCR produces:

``` text
Sales = 800
Expense = 300
Quantity Sold = 16
Price = 50
```

The parser converts it to:

``` text
revenue = 800
expenses = 300
quantity_sold = 16
selling_price = 50
profit = 500
```

The transaction is then saved and passed to the risk system.

------------------------------------------------------------------------

# 15. How ESP32-S3 Connects to the Python Application

Both the computer and ESP32-S3 must be on a network that allows the
ESP32 to reach the computer running Flask.

Example:

``` text
Computer
IP: 192.168.1.10
Port: 5000

ESP32-S3
Wi-Fi connected
        |
        v
http://192.168.1.10:5000
```

The Flask server should listen on:

``` text
0.0.0.0
```

which your current application already does.

Do not use:

``` text
localhost
```

inside the ESP32 firmware because `localhost` on the ESP32 means the
ESP32 itself.

The ESP32 needs the computer's LAN IP address.

------------------------------------------------------------------------

# 16. How ESP32-CAM Connects to the Application

Same principle:

``` text
ESP32-CAM
     |
     | Wi-Fi
     v
Computer running Flask
     |
     v
/api/hardware/image
```

The server URL should be configurable in the ESP32-CAM firmware.

------------------------------------------------------------------------

# 17. Hardware Testing Strategy

Do not immediately try to make the complete system work.

Test in layers.

## Test 1 --- Flask

Confirm:

``` text
python app.py
```

works.

Open:

``` text
http://localhost:5000
```

The existing UI must appear unchanged.

------------------------------------------------------------------------

## Test 2 --- Existing risk model

Create/add a transaction manually.

Verify:

``` text
CSV updated
     ↓
Risk API works
     ↓
Prediction displayed
```

------------------------------------------------------------------------

## Test 3 --- Audio without ESP32

Before using the physical microphone:

``` text
Audio file
   ↓
Flask
   ↓
Speech-to-text
   ↓
Transaction
```

This isolates software problems from hardware problems.

------------------------------------------------------------------------

## Test 4 --- OCR without ESP32-CAM

Use a normal image:

``` text
Image file
   ↓
Flask
   ↓
OCR
   ↓
Transaction
```

This confirms OCR works before introducing camera hardware.

------------------------------------------------------------------------

## Test 5 --- ESP32-S3 without AI

First verify:

``` text
Button
 ↓
ESP32-S3
 ↓
OLED
```

Then verify:

``` text
ESP32-S3
 ↓
Wi-Fi
 ↓
Flask
```

Only after that add microphone recording.

------------------------------------------------------------------------

## Test 6 --- ESP32-CAM without OCR

First verify:

``` text
ESP32-CAM
 ↓
Capture image
 ↓
Send image
 ↓
Flask receives image
```

Then enable OCR.

------------------------------------------------------------------------

## Test 7 --- Full voice pipeline

``` text
Button
 ↓
INMP441
 ↓
ESP32-S3
 ↓
Wi-Fi
 ↓
Flask
 ↓
Speech-to-text
 ↓
Transaction parser
 ↓
CSV
 ↓
Random Forest
 ↓
Risk
 ↓
Dashboard
```

------------------------------------------------------------------------

## Test 8 --- Full camera pipeline

``` text
ESP32-CAM
 ↓
Image
 ↓
Wi-Fi
 ↓
Flask
 ↓
OCR
 ↓
Transaction parser
 ↓
CSV
 ↓
Random Forest
 ↓
Risk
 ↓
Dashboard
```

------------------------------------------------------------------------

# 18. What Counts as a Successful Prototype?

The project should be considered successful when both of these flows
work.

## Success Flow A --- Voice

A real person can:

``` text
Press button
    ↓
Speak
    ↓
ESP32-S3 records
    ↓
Flask receives audio
    ↓
Speech converted to text
    ↓
Transaction extracted
    ↓
Record saved
    ↓
Risk model runs
    ↓
Dashboard updates
```

------------------------------------------------------------------------

## Success Flow B --- Camera

A real person can:

``` text
Provide handwritten transaction
    ↓
ESP32-CAM takes image
    ↓
Flask receives image
    ↓
OCR extracts information
    ↓
Transaction extracted
    ↓
Record saved
    ↓
Risk model runs
    ↓
Dashboard updates
```

------------------------------------------------------------------------

# 19. Final Demonstration Scenario

For an Avishkar/demo presentation, demonstrate this:

### Scenario

A woman sells homemade food.

She says:

> "Today I sold 20 packets at 50 rupees each and spent 600 rupees."

The device records it.

The application calculates:

``` text
Quantity Sold = 20
Selling Price = ₹50
Revenue = ₹1,000
Expenses = ₹600
Profit = ₹400
Profit Margin = 40%
```

The transaction is stored.

Then show the dashboard.

If previous records indicate deteriorating business performance, the
model can show:

``` text
BUSINESS STATUS: AT RISK

Warnings:
- Profit has decreased.
- Expenses have increased.

Recommendation:
Review recent expenses and monitor your profit margin.
```

This demonstrates the complete chain:

``` text
REAL PERSON
    ↓
REAL HARDWARE
    ↓
REAL DATA
    ↓
REAL PYTHON PROCESSING
    ↓
REAL STORED TRANSACTION
    ↓
REAL ML MODEL
    ↓
REAL BUSINESS INSIGHT
```

------------------------------------------------------------------------

# 20. Development Roadmap

## Phase 1 --- Existing application

-   [ ] Backup project
-   [ ] Verify Flask
-   [ ] Verify existing UI
-   [ ] Verify CSV
-   [ ] Verify Random Forest
-   [ ] Verify risk API

## Phase 2 --- Backend organization

-   [ ] Create services/
-   [ ] Create routes/
-   [ ] Create utils/
-   [ ] Move logic safely
-   [ ] Keep UI unchanged

## Phase 3 --- Voice

-   [ ] Add speech service
-   [ ] Add transaction parser
-   [ ] Add audio upload endpoint
-   [ ] Test with audio file
-   [ ] Connect ESP32-S3
-   [ ] Test real INMP441

## Phase 4 --- Camera

-   [ ] Add OCR service
-   [ ] Add image upload endpoint
-   [ ] Test with normal image
-   [ ] Connect ESP32-CAM
-   [ ] Test real camera

## Phase 5 --- Intelligence

-   [ ] Connect transaction data to existing model
-   [ ] Verify feature engineering
-   [ ] Verify prediction
-   [ ] Add warnings
-   [ ] Add recommendations

## Phase 6 --- Final integration

-   [ ] Voice → application
-   [ ] Camera → application
-   [ ] CSV → model
-   [ ] Model → dashboard
-   [ ] OLED status messages
-   [ ] Error handling
-   [ ] End-to-end demonstration

------------------------------------------------------------------------

# 21. Important Rules for Development

### Rule 1 --- Do not replace the existing model

Keep:

``` text
business_risk_model.pkl
business_type_encoder.pkl
```

unless retraining is intentionally planned later.

### Rule 2 --- Do not redesign the UI

Existing:

``` text
templates/
static/css/
static/js/
```

should be preserved.

New functionality should be integrated into the existing design.

### Rule 3 --- Hardware does not need to run AI

Use:

``` text
ESP32 = capture + communication
Computer/Python = AI + OCR + speech + ML
```

### Rule 4 --- Test software before hardware

First:

``` text
File → Flask → AI → CSV → Model
```

Then:

``` text
ESP32 → Flask → AI → CSV → Model
```

This makes debugging much easier.

### Rule 5 --- Do not connect hardware directly to the ML model

The correct architecture is:

``` text
Hardware
   ↓
API
   ↓
Python processing
   ↓
Structured data
   ↓
ML model
```

------------------------------------------------------------------------

# 22. Final Architecture in One Diagram

``` text
                         USER
                          |
             +------------+------------+
             |                         |
             v                         v
        SPEAK VOICE              HANDWRITTEN DATA
             |                         |
             v                         v
        INMP441 🎤                ESP32-CAM 📷
             |                         |
             v                         |
         ESP32-S3                      |
             |                         |
             +----------- Wi-Fi -------+
                         |
                         v
                  FLASK APPLICATION
                         |
             +-----------+-----------+
             |                       |
             v                       v
       SPEECH SERVICE           OCR SERVICE
             |                       |
             +-----------+-----------+
                         |
                         v
                TRANSACTION PARSER
                         |
                         v
                    VALIDATION
                         |
                         v
                BUSINESS RECORDS
                         |
                         v
               FEATURE ENGINEERING
                         |
                         v
              RANDOM FOREST MODEL
                         |
                         v
                  RISK ASSESSMENT
                         |
             +-----------+-----------+
             |                       |
             v                       v
          WARNINGS            RECOMMENDATIONS
             |                       |
             +-----------+-----------+
                         |
                         v
                 EXISTING DASHBOARD
                         |
                         v
                USER UNDERSTANDS
                BUSINESS HEALTH
```

## Final objective

The finished Swayam Lakshmi prototype should prove one simple idea:

**A woman should be able to record her business activity through simple
voice or camera input, without needing to manually enter complex data,
and the system should convert that information into useful business-risk
insights.**


| Component              | Module Pin | ESP32-S3 Connection         | Details                                                        |
| ---------------------- | ---------- | --------------------------- | -------------------------------------------------------------- |
| **Push Button**        | Pin 1      | **GPIO 4**                  | Configured as `INPUT_PULLUP`; button press reads **LOW**       |
| **Push Button**        | Pin 2      | **GND**                     | Common ground                                                  |
| **OLED Display (I2C)** | VDD        | **3.3V**                    | Power supply                                                   |
| **OLED Display (I2C)** | GND        | **GND**                     | Ground                                                         |
| **OLED Display (I2C)** | SDA        | **GPIO 8**                  | I2C data line                                                  |
| **OLED Display (I2C)** | SCL / SCK  | **GPIO 9**                  | I2C clock line                                                 |
| **INMP441 Microphone** | VDD        | **3.3V**                    | Microphone power                                               |
| **INMP441 Microphone** | GND        | **GND**                     | Ground                                                         |
| **INMP441 Microphone** | WS / LRCLK | **GPIO 16**                 | I2S Word Select / Left-Right Clock                             |
| **INMP441 Microphone** | SD         | **GPIO 17**                 | I2S audio data output                                          |
| **INMP441 Microphone** | SCK / BCLK | **GPIO 15**                 | I2S Bit Clock                                                  |
| **INMP441 Microphone** | L/R        | **GND**                     | Selects the microphone channel configuration used in our setup |
| **ESP32-S3**           | 3.3V       | OLED + INMP441 VDD          | Common 3.3V power rail                                         |
| **ESP32-S3**           | GND        | Button + OLED + INMP441 GND | All components must share a common ground                      |


| Function         | GPIO        |
| ---------------- | ----------- |
| Push Button      | **GPIO 4**  |
| OLED SDA         | **GPIO 8**  |
| OLED SCL         | **GPIO 9**  |
| INMP441 SCK/BCLK | **GPIO 15** |
| INMP441 WS/LRCLK | **GPIO 16** |
| INMP441 SD       | **GPIO 17** |


