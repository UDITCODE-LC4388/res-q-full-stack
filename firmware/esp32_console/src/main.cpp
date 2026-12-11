/*
 * ResQ-Fraud Tier 1 Hardware Console Firmware (ESP32 + SSD1306 128x64 OLED + 3 LEDs + Encoder + 3 Buttons)
 * Speaks 1 JSON line per message over 115200 baud USB Serial.
 * Never claims live card reading: displays REPLAY on every frame.
 */
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

// GPIO Pin Assignments
const int LED_GREEN  = 25; // PASS
const int LED_AMBER  = 26; // PARTIAL
const int LED_RED    = 27; // FAIL
const int BTN_PLAY   = 32;
const int BTN_STEP   = 33;
const int BTN_ARM    = 14;
const int ENC_CLK    = 18;
const int ENC_DT     = 19;

const unsigned long HEARTBEAT_TIMEOUT_MS = 5000;
unsigned long lastRxMs = 0;
bool linkLost = false;
int lastEncClk = HIGH;

void setVerdictLEDs(const char* verdict) {
  digitalWrite(LED_GREEN, strcmp(verdict, "PASS") == 0 ? HIGH : LOW);
  digitalWrite(LED_AMBER, strcmp(verdict, "PARTIAL") == 0 ? HIGH : LOW);
  digitalWrite(LED_RED,   strcmp(verdict, "FAIL") == 0 ? HIGH : LOW);
}

void drawLinkLost() {
  digitalWrite(LED_GREEN, LOW);
  digitalWrite(LED_AMBER, LOW);
  digitalWrite(LED_RED, LOW);
  display.clearDisplay();
  display.setTextSize(2);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(10, 22);
  display.println("LINK LOST");
  display.display();
}

void sendInput(const char* ctrl, int val) {
  StaticJsonDocument<128> doc;
  doc["t"] = "input";
  doc["control"] = ctrl;
  doc["value"] = val;
  serializeJson(doc, Serial);
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_AMBER, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BTN_PLAY, INPUT_PULLUP);
  pinMode(BTN_STEP, INPUT_PULLUP);
  pinMode(BTN_ARM, INPUT_PULLUP);
  pinMode(ENC_CLK, INPUT_PULLUP);
  pinMode(ENC_DT, INPUT_PULLUP);
  lastEncClk = digitalRead(ENC_CLK);

  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 0);
  display.println("RESQ-FRAUD REPLAY");
  display.println("Awaiting gateway...");
  display.display();

  StaticJsonDocument<128> hello;
  hello["t"] = "hello";
  hello["proto"] = "1.0";
  hello["fw"] = "0.1.0";
  hello["id"] = "esp32-console-01";
  serializeJson(hello, Serial);
  Serial.println();
  lastRxMs = millis();
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    StaticJsonDocument<384> doc;
    if (deserializeJson(doc, line) == DeserializationError::Ok) {
      lastRxMs = millis();
      linkLost = false;
      const char* t = doc["t"] | "";
      if (strcmp(t, "verdict") == 0) {
        setVerdictLEDs(doc["verdict"] | "FAIL");
      } else if (strcmp(t, "frame") == 0) {
        display.clearDisplay();
        display.setTextSize(1);
        display.setCursor(0, 0);
        display.printf("REPLAY [%s] #%d", doc["ds"] | "ieee", (int)(doc["seq"] | 0));
        display.setCursor(0, 14);
        display.printf("Row: %d", (int)(doc["row"] | 0));
        display.setCursor(0, 26);
        display.printf("p_c: %.3f  Band:%s", (float)(doc["pc"] | 0.0), (bool)(doc["band"] | false) ? "Y" : "N");
        display.setCursor(0, 38);
        display.printf("Dec: %s  K:%d/10k", doc["dec"] | "PASS", (int)(doc["k"] | 25));
        display.display();

        StaticJsonDocument<64> ack;
        ack["t"] = "ack";
        ack["seq"] = (int)(doc["seq"] | 0);
        serializeJson(ack, Serial);
        Serial.println();
      }
    }
  }

  if (!linkLost && (millis() - lastRxMs > HEARTBEAT_TIMEOUT_MS)) {
    linkLost = true;
    drawLinkLost();
  }

  // Rotary encoder budget delta
  int clk = digitalRead(ENC_CLK);
  if (clk != lastEncClk && clk == LOW) {
    int delta = (digitalRead(ENC_DT) != clk) ? 5 : -5;
    sendInput("BUDGET_DELTA", delta);
  }
  lastEncClk = clk;

  if (digitalRead(BTN_STEP) == LOW) { sendInput("STEP", 1); delay(200); }
  if (digitalRead(BTN_PLAY) == LOW) { sendInput("PLAY_PAUSE", 1); delay(200); }
  if (digitalRead(BTN_ARM)  == LOW) { sendInput("ARM_NEXT", 1); delay(200); }
}
