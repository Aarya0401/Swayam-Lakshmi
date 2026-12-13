/*
  Project Swayam Lakshmi — ESP32-S3 firmware
  -------------------------------------------
  Hardware: ESP32-S3, push button, SSD1306 OLED (I2C), INMP441 mic (I2S).
  No camera code here by design — ESP32-CAM is handled separately.

  GPIO wiring — taken exactly from the project's hardware diagram /
  pin table, nothing invented here:

    Push Button        -> GPIO 4   (INPUT_PULLUP; pressed reads LOW)
    OLED SDA           -> GPIO 8
    OLED SCL           -> GPIO 9
    INMP441 SCK/BCLK   -> GPIO 15
    INMP441 WS/LRCLK   -> GPIO 16
    INMP441 SD         -> GPIO 17
    INMP441 L/R        -> tied to GND (per diagram -> mic is on I2S LEFT channel)

  Behaviour:
    Boot          -> OLED: "PROJECT LAKSHMI" / "System Ready"
    Button press  -> OLED: "Listening..." while recording from the INMP441
    After record  -> uploads the clip over Wi-Fi as multipart/form-data
                     to POST {SERVER_HOST}:{SERVER_PORT}{UPLOAD_PATH}
                     (matches the Flask backend's POST /api/hardware/audio)

  BUSINESS_ID (in secrets.h) may only contain letters, digits, spaces and + - _ ( ) .  (max 80 chars);
  the server rejects anything else.

  Libraries needed (Arduino Library Manager):
    - Adafruit GFX Library
    - Adafruit SSD1306
  (WiFi.h, HTTPClient.h, Wire.h, driver/i2s.h ship with the ESP32 board package.)

  Board package: this uses the LEGACY driver/i2s.h API (i2s_driver_install /
  i2s_set_pin / i2s_read). That API works on arduino-esp32 core 2.0.x.
  If you're on core 3.x (ESP-IDF 5), the legacy driver is deprecated in
  favour of driver/i2s_std.h — same wiring, but the I2S setup code below
  would need porting to the new API. Flag this before flashing if you're
  not sure which core you're on.

  IMPORTANT — things I could NOT verify without physical hardware:
    - The bit-shift used to convert the INMP441's 32-bit I2S frames down
      to 16-bit PCM (see MIC_SHIFT_BITS below) is a commonly-used starting
      value, not something tuned against your actual mic/board. If
      recordings come out too quiet or too loud/clipped, adjust
      MIC_SHIFT_BITS up or down.
    - OLED_WIDTH/OLED_HEIGHT assume the common 128x64 SSD1306 panel shown
      in the diagram photo. If yours is 128x32, change OLED_HEIGHT.
    - OLED_I2C_ADDR assumes the common 0x3C address; some modules use 0x3D.
    I couldn't compile or flash this in my environment (no ESP32 toolchain,
    no physical board) — I've written it to standard, widely-used patterns
    for this exact chip/mic/display combo, but please treat first flash as
    a bring-up step, not a guaranteed-working drop-in.
*/

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <driver/i2s.h>

// This sketch uses the legacy I2S driver (arduino-esp32 core 2.0.x). On core 3.x it will not compile.
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
#error "Use ESP32 board package 2.0.17 (Tools > Board > Boards Manager), or port the I2S code to driver/i2s_std.h."
#endif

// Wi-Fi name/password, server address, business id and API key live in secrets.h (NOT in git).
// Copy secrets.h.example to secrets.h next to this file and fill it in.
#include "secrets.h"

// ============================================================
// USER CONFIG (non-secret). Secrets are in secrets.h
// ============================================================
String   UPLOAD_PATH  = "/api/hardware/audio";
String   LANGUAGE     = "mr-IN";          // matches the voice-entry default in the web UI

// ============================================================
// GPIO PINS — from the hardware diagram, do not change without
// re-checking the diagram
// ============================================================
#define BUTTON_PIN    4
#define OLED_SDA_PIN  8
#define OLED_SCL_PIN  9
#define I2S_SCK_PIN   15   // BCLK
#define I2S_WS_PIN    16   // LRCLK / WS
#define I2S_SD_PIN    17   // INMP441 data out -> ESP32 data in

// ============================================================
// OLED CONFIG
// ============================================================
#define OLED_WIDTH     128
#define OLED_HEIGHT    64      // change to 32 if your panel is 128x32
#define OLED_I2C_ADDR  0x3C    // some modules use 0x3D — check yours if init fails
#define OLED_RESET_PIN -1      // no dedicated reset pin on this module
Adafruit_SSD1306 display(OLED_WIDTH, OLED_HEIGHT, &Wire, OLED_RESET_PIN);

// ============================================================
// AUDIO CONFIG
// ============================================================
#define SAMPLE_RATE           16000
#define RECORD_SECONDS        5
#define BITS_PER_SAMPLE_OUT   16       // output WAV bit depth
#define I2S_PORT               I2S_NUM_0
#define MIC_SHIFT_BITS         14      // see header note above — tune if needed
#define AUDIO_BUFFER_SAMPLES  (SAMPLE_RATE * RECORD_SECONDS)
#define WAV_HEADER_SIZE        44

// Recording buffer, allocated once at boot. Prefers PSRAM (most
// ESP32-S3 dev boards have it); falls back to internal RAM if PSRAM
// isn't present/enabled. 5s @ 16kHz mono 16-bit = ~156 KB.
int16_t* audioBuffer = nullptr;

bool bootFailed = false;
unsigned long lastButtonEventMs = 0;
const unsigned long DEBOUNCE_MS = 250;

// ---- response helpers: begin
// The server answers HTTP 200 both when it SAVED the entry and when it understood only part of it
// (nothing saved). Only a saved entry carries a "record" object, so that is what we look for.
bool responseSaved(const String &r) { return r.indexOf("\"record\"") >= 0; }

// "at_risk" | "watch" | "stable" | "" (empty until the business has two entries)
String responseBand(const String &r) {
  int k = r.indexOf("\"band\"");
  if (k < 0) return "";
  String tail = r.substring(k + 6, k + 6 + 24);
  if (tail.indexOf("at_risk") >= 0) return "at_risk";
  if (tail.indexOf("watch") >= 0) return "watch";
  if (tail.indexOf("stable") >= 0) return "stable";
  return "";
}
// ---- response helpers: end

// ============================================================
// OLED helper
// ============================================================
void oledShow(const String &line1, const String &line2 = "", const String &line3 = "") {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 0);
  display.println(line1);
  if (line2.length()) display.println(line2);
  if (line3.length()) display.println(line3);
  display.display();
}

// ============================================================
// Wi-Fi
// ============================================================
bool connectWiFi() {
  oledShow("PROJECT LAKSHMI", "Connecting WiFi...");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  const unsigned long WIFI_TIMEOUT_MS = 15000;
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < WIFI_TIMEOUT_MS) {
    delay(300);
  }
  return WiFi.status() == WL_CONNECTED;
}

// ============================================================
// I2S setup for the INMP441
// ============================================================
bool i2sInit() {
  i2s_config_t i2s_config = {
    .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
    .sample_rate = SAMPLE_RATE,
    .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,  // INMP441 sends 24-bit data in a 32-bit frame
    .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,   // L/R tied to GND -> mic on the LEFT channel
    .communication_format = I2S_COMM_FORMAT_STAND_I2S,
    .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
    .dma_buf_count = 8,
    .dma_buf_len = 256,
    .use_apll = false,
    .tx_desc_auto_clear = false,
    .fixed_mclk = 0
  };

  i2s_pin_config_t pin_config = {
    .bck_io_num = I2S_SCK_PIN,
    .ws_io_num = I2S_WS_PIN,
    .data_out_num = I2S_PIN_NO_CHANGE,
    .data_in_num = I2S_SD_PIN
  };

  if (i2s_driver_install(I2S_PORT, &i2s_config, 0, NULL) != ESP_OK) return false;
  if (i2s_set_pin(I2S_PORT, &pin_config) != ESP_OK) return false;
  i2s_zero_dma_buffer(I2S_PORT);
  return true;
}

// Reads raw 32-bit I2S frames in chunks, downshifts each to 16-bit
// PCM, and writes into audioBuffer starting at sampleOffset. Returns
// how many 16-bit samples were actually written.
size_t i2sReadChunk(size_t sampleOffset, size_t maxSamples) {
  const size_t CHUNK_SAMPLES = 512;
  static int32_t raw[CHUNK_SAMPLES];
  size_t bytesRead = 0;

  size_t samplesToRead = min(CHUNK_SAMPLES, maxSamples);
  i2s_read(I2S_PORT, raw, samplesToRead * sizeof(int32_t), &bytesRead, portMAX_DELAY);
  size_t samplesRead = bytesRead / sizeof(int32_t);

  for (size_t i = 0; i < samplesRead; i++) {
    int32_t sample32 = raw[i] >> MIC_SHIFT_BITS;
    if (sample32 > 32767) sample32 = 32767;
    if (sample32 < -32768) sample32 = -32768;
    audioBuffer[sampleOffset + i] = (int16_t)sample32;
  }
  return samplesRead;
}

// ============================================================
// WAV header (PCM, mono, 16-bit)
// ============================================================
void writeWavHeader(uint8_t* header, uint32_t dataBytes) {
  uint32_t sampleRate = SAMPLE_RATE;
  uint16_t bitsPerSample = BITS_PER_SAMPLE_OUT;
  uint16_t numChannels = 1;
  uint32_t byteRate = sampleRate * numChannels * bitsPerSample / 8;
  uint16_t blockAlign = numChannels * bitsPerSample / 8;
  uint32_t chunkSize = 36 + dataBytes;
  uint32_t subchunk1Size = 16;
  uint16_t audioFormat = 1; // PCM

  memcpy(header,      "RIFF", 4);
  memcpy(header + 4,  &chunkSize, 4);
  memcpy(header + 8,  "WAVE", 4);
  memcpy(header + 12, "fmt ", 4);
  memcpy(header + 16, &subchunk1Size, 4);
  memcpy(header + 20, &audioFormat, 2);
  memcpy(header + 22, &numChannels, 2);
  memcpy(header + 24, &sampleRate, 4);
  memcpy(header + 28, &byteRate, 4);
  memcpy(header + 32, &blockAlign, 2);
  memcpy(header + 34, &bitsPerSample, 2);
  memcpy(header + 36, "data", 4);
  memcpy(header + 40, &dataBytes, 4);
}

// ============================================================
// Recording
// ============================================================
size_t recordAudio() {
  oledShow("PROJECT LAKSHMI", "Listening...");

  size_t totalSamples = 0;
  while (totalSamples < AUDIO_BUFFER_SAMPLES) {
    size_t got = i2sReadChunk(totalSamples, AUDIO_BUFFER_SAMPLES - totalSamples);
    if (got == 0) break;  // I2S read failed/timed out — stop rather than spin
    totalSamples += got;
  }
  return totalSamples;
}

// ============================================================
// Upload (multipart/form-data, matches Flask's request.files['file'])
// ============================================================
bool uploadAudio(size_t sampleCount, String &responseOut, int &statusOut) {
  oledShow("PROJECT LAKSHMI", "Uploading...");

  uint32_t dataBytes = sampleCount * sizeof(int16_t);
  uint8_t wavHeader[WAV_HEADER_SIZE];
  writeWavHeader(wavHeader, dataBytes);

  const String boundary = "----SwayamLakshmiBoundary7MA4YWxk";
  String bodyStart =
    "--" + boundary + "\r\n" +
    "Content-Disposition: form-data; name=\"business_id\"\r\n\r\n" +
    BUSINESS_ID + "\r\n" +
    "--" + boundary + "\r\n" +
    "Content-Disposition: form-data; name=\"language\"\r\n\r\n" +
    LANGUAGE + "\r\n" +
    "--" + boundary + "\r\n" +
    "Content-Disposition: form-data; name=\"file\"; filename=\"recording.wav\"\r\n" +
    "Content-Type: audio/wav\r\n\r\n";
  String bodyEnd = "\r\n--" + boundary + "--\r\n";

  size_t totalLen = bodyStart.length() + WAV_HEADER_SIZE + dataBytes + bodyEnd.length();

  uint8_t* body = (uint8_t*) ps_malloc(totalLen);       // prefer PSRAM
  if (!body) body = (uint8_t*) malloc(totalLen);           // fall back to internal RAM
  if (!body) {
    responseOut = "Out of memory building the upload body.";
    statusOut = -1;
    return false;
  }

  size_t pos = 0;
  memcpy(body + pos, bodyStart.c_str(), bodyStart.length()); pos += bodyStart.length();
  memcpy(body + pos, wavHeader, WAV_HEADER_SIZE);             pos += WAV_HEADER_SIZE;
  memcpy(body + pos, audioBuffer, dataBytes);                 pos += dataBytes;
  memcpy(body + pos, bodyEnd.c_str(), bodyEnd.length());      pos += bodyEnd.length();

  HTTPClient http;
  String url = "http://" + SERVER_HOST + ":" + String(SERVER_PORT) + UPLOAD_PATH;
  http.begin(url);
  http.addHeader("Content-Type", "multipart/form-data; boundary=" + boundary);
  if (API_KEY.length()) http.addHeader("X-API-Key", API_KEY);
  http.setTimeout(20000);

  int code = http.POST(body, totalLen);
  free(body);

  statusOut = code;
  responseOut = (code > 0) ? http.getString() : http.errorToString(code);
  http.end();

  return code == 200;
}

// ============================================================
// One full button-press cycle: record -> upload -> show result
// ============================================================
void handleRecordingCycle() {
  size_t samplesRecorded = recordAudio();

  if (samplesRecorded == 0) {
    oledShow("PROJECT LAKSHMI", "ERROR:", "No audio captured");
    Serial.println("[ERROR] I2S read returned 0 samples.");
    delay(2000);
    oledShow("PROJECT LAKSHMI", "System Ready");
    return;
  }

  if (WiFi.status() != WL_CONNECTED) {
    oledShow("PROJECT LAKSHMI", "Reconnecting", "WiFi...");
    if (!connectWiFi()) {
      oledShow("PROJECT LAKSHMI", "ERROR:", "WiFi lost");
      Serial.println("[ERROR] WiFi reconnect failed.");
      delay(2000);
      oledShow("PROJECT LAKSHMI", "System Ready");
      return;
    }
  }

  String response;
  int httpStatus = 0;
  bool ok = uploadAudio(samplesRecorded, response, httpStatus);

  Serial.print("[UPLOAD] HTTP status: ");
  Serial.println(httpStatus);
  Serial.print("[UPLOAD] Server response: ");
  Serial.println(response);

  if (ok && responseSaved(response)) {
    String band = responseBand(response);
    String line3 = band == "at_risk" ? "Status: AT RISK"
                 : band == "watch"   ? "Status: WATCH"
                 : band == "stable"  ? "Status: STABLE"
                                     : "Risk: after 2 entries";
    oledShow("PROJECT LAKSHMI", "SAVED", line3);
  } else if (ok) {
    oledShow("PROJECT LAKSHMI", "NOT SAVED", "Say type + 4 numbers");   // heard some, not all
  } else if (httpStatus == 422) {
    oledShow("PROJECT LAKSHMI", "NOT SAVED", "Could not hear you");
  } else {
    oledShow("PROJECT LAKSHMI", "Upload FAILED", "HTTP " + String(httpStatus));
  }

  delay(2500);
  oledShow("PROJECT LAKSHMI", "System Ready");
}

// ============================================================
// Setup / Loop
// ============================================================
void setup() {
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);

  Wire.begin(OLED_SDA_PIN, OLED_SCL_PIN);
  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_I2C_ADDR)) {
    // Nothing to show on-screen if the screen itself failed to init —
    // this is visible only over Serial.
    Serial.println("[ERROR] OLED init failed. Check wiring/I2C address.");
    bootFailed = true;
    return;
  }

  oledShow("PROJECT LAKSHMI", "Starting...");

  size_t audioBufferBytes = AUDIO_BUFFER_SAMPLES * sizeof(int16_t);
  audioBuffer = (int16_t*) ps_malloc(audioBufferBytes);   // prefer PSRAM
  if (!audioBuffer) {
    audioBuffer = (int16_t*) malloc(audioBufferBytes);    // fall back to internal RAM
  }
  if (!audioBuffer) {
    oledShow("PROJECT LAKSHMI", "ERROR:", "No memory for audio");
    Serial.println("[ERROR] Could not allocate audio buffer.");
    bootFailed = true;
    return;
  }

  if (!i2sInit()) {
    oledShow("PROJECT LAKSHMI", "ERROR:", "Mic init failed");
    Serial.println("[ERROR] I2S driver install/pin config failed.");
    bootFailed = true;
    return;
  }

  if (!connectWiFi()) {
    oledShow("PROJECT LAKSHMI", "WiFi failed", "Retry on button");
    Serial.println("[WARN] Could not connect to WiFi at boot; will retry when the button is pressed.");
    delay(2000);
  }

  oledShow("PROJECT LAKSHMI", "System Ready");
  Serial.println("[BOOT] Ready.");
}

void loop() {
  if (bootFailed) {
    delay(1000);   // stay in error state; screen already shows why
    return;
  }

  if (digitalRead(BUTTON_PIN) == LOW && millis() - lastButtonEventMs > DEBOUNCE_MS) {
    lastButtonEventMs = millis();
    handleRecordingCycle();
    unsigned long t0 = millis();
    while (digitalRead(BUTTON_PIN) == LOW && millis() - t0 < 5000) delay(10);   // no re-trigger while held
    lastButtonEventMs = millis();
  }

  delay(20);
}