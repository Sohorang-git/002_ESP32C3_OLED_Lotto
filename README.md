# 002 ESP32-C3 OLED Lotto

ESP32-C3-DevKitM-1 and a DFR0647 SSD1306 128x32 OLED lotto number generator.

The analysis tool crawls official Lotto 6/45 draw results, calculates a transparent weighted heuristic, and writes the selected six numbers into the Arduino sketch header.

> Lotto draws are random. This project is for statistics practice and entertainment, not a guarantee of winning.

## Hardware

- ESP32-C3-DevKitM-1
- DFRobot DFR0647 OLED, SSD1306 128x32 I2C
- OLED SDA: GPIO5
- OLED SCL: GPIO6
- Built-in RGB LED: GPIO8, kept off
- BOOT button: GPIO9, generates another weighted pick

## Files

- `002_ESP32C3_OLED_Lotto.ino`: Arduino sketch.
- `lotto_prediction.h`: generated prediction data used by the sketch.
- `tools/analyze_lotto.py`: crawler and statistical heuristic.
- `data/lotto_645_history.csv`: crawled historical draw data.
- `data/analysis_report.md`: generated analysis report.

## Regenerate Prediction

```powershell
python tools/analyze_lotto.py
```

The crawler tries the official Dhlottery endpoint first for individual draws and uses Rottery year/result pages as a stable fallback when the official site returns a queue page.

Then build and upload:

```powershell
arduino-cli compile --fqbn esp32:esp32:esp32c3 .
arduino-cli upload -p COM3 --fqbn esp32:esp32:esp32c3 .
```
