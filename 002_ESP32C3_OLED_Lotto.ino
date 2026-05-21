#include <U8g2lib.h>
#include "lotto_prediction.h"

const int RGB_LED_PIN = 8;
const int BOOT_BUTTON_PIN = 9;
const int OLED_SDA_PIN = 5;
const int OLED_SCL_PIN = 6;
const unsigned long DEBOUNCE_MS = 50;

U8G2_SSD1306_128X32_UNIVISION_F_HW_I2C u8g2(
  U8G2_R0,
  U8X8_PIN_NONE,
  OLED_SCL_PIN,
  OLED_SDA_PIN
);

uint8_t currentPick[6];
bool lastButtonReading = HIGH;
bool stableButtonState = HIGH;
unsigned long lastDebounceAt = 0;
uint32_t randomState = 0x6452026UL;

void sortPick(uint8_t *pick) {
  for (int i = 0; i < 5; i++) {
    for (int j = i + 1; j < 6; j++) {
      if (pick[j] < pick[i]) {
        uint8_t tmp = pick[i];
        pick[i] = pick[j];
        pick[j] = tmp;
      }
    }
  }
}

bool containsNumber(const uint8_t *pick, int count, uint8_t number) {
  for (int i = 0; i < count; i++) {
    if (pick[i] == number) {
      return true;
    }
  }
  return false;
}

float randomUnit() {
  randomState = randomState * 1664525UL + 1013904223UL;
  return (randomState & 0x00FFFFFFUL) / 16777216.0f;
}

uint8_t weightedNumber() {
  float target = randomUnit();
  float cumulative = 0.0f;

  for (int i = 0; i < 45; i++) {
    cumulative += LOTTO_NUMBER_PROBABILITY[i];
    if (target <= cumulative) {
      return i + 1;
    }
  }

  return 45;
}

void generateWeightedPick() {
  int count = 0;
  while (count < 6) {
    uint8_t number = weightedNumber();
    if (!containsNumber(currentPick, count, number)) {
      currentPick[count] = number;
      count++;
    }
  }
  sortPick(currentPick);
}

void useRecommendedPick() {
  for (int i = 0; i < 6; i++) {
    currentPick[i] = LOTTO_RECOMMENDED[i];
  }
}

void drawPick(const char *title) {
  char firstLine[22];
  char secondLine[22];

  snprintf(firstLine, sizeof(firstLine), "%02d %02d %02d",
           currentPick[0], currentPick[1], currentPick[2]);
  snprintf(secondLine, sizeof(secondLine), "%02d %02d %02d",
           currentPick[3], currentPick[4], currentPick[5]);

  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_5x8_tr);
  u8g2.drawStr(0, 8, title);
  u8g2.drawStr(78, 8, "BOOT=New");
  u8g2.setFont(u8g2_font_9x15B_tr);
  u8g2.drawStr(0, 22, firstLine);
  u8g2.drawStr(0, 32, secondLine);
  u8g2.sendBuffer();
}

void updateButton() {
  bool reading = digitalRead(BOOT_BUTTON_PIN);

  if (reading != lastButtonReading) {
    lastDebounceAt = millis();
  }

  if (millis() - lastDebounceAt > DEBOUNCE_MS && reading != stableButtonState) {
    stableButtonState = reading;
    if (stableButtonState == LOW) {
      randomState ^= micros();
      generateWeightedPick();
      drawPick("Weighted Pick");
    }
  }

  lastButtonReading = reading;
}

void setup() {
  neopixelWrite(RGB_LED_PIN, 0, 0, 0);
  pinMode(BOOT_BUTTON_PIN, INPUT_PULLUP);

  u8g2.begin();
  u8g2.setPowerSave(0);

  useRecommendedPick();
  drawPick("Recommended");
}

void loop() {
  updateButton();
  delay(25);
}
