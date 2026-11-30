# Reference: what changed after the final report and PPT

Written 2026-11-30. The report (`Team11_LabDip_IoT_Final_Report.docx`) and the deck (`Team11_LabDip_IoT_Final_Presentation.pptx`) were **not** changed. This file lists what is now different, so the team can answer questions correctly in the viva and the SEE.

## 1. Where each part runs (the "MQTT, so how is it edge AI?" answer)

MQTT is only the transport: the broker relays messages and runs no model. Computation happens on the devices or the local laptop; only small JSON results (about 0.5 KB per reading) travel over MQTT.

| Computation | Runs on | Edge? |
|---|---|---|
| Colour to CIE Lab (two-point calibration), CIE76 ΔE, PASS/FAIL, bath alert | ESP32 rig | yes, on the device |
| Wet-to-dry colour model (35-term polynomial, 604 B) | ESP32 rig, in the main firmware since 2026-11-30 (`WET` command) | yes, on the device |
| Camera colour, ΔE2000, levelness grid | laptop (the ESP32-CAM only takes the photo) | local, not on the camera |
| Texture model (YOLOv8n-cls, NCNN 5.6 MB) | laptop now; Raspberry Pi in future work | local; on-device once on the Pi |
| Analytics (OLS/ANOVA, Random Forest, expected ΔE) | laptop | local |
| MQTT broker (`broker.hivemq.com`) | cloud | relay only, no models; a local Mosquitto broker is future work |

Honest limit: because the broker is public and in the cloud, the whole loop needs the internet today. The ESP32 still computes and shows readings (OLED, serial) with Wi-Fi off.

## 2. Measured numbers that replace "expected" values

| Item | Report / PPT says | Now measured (2026-11-30) |
|---|---|---|
| Wet-to-dry model latency on the ESP32 | ≈ 15 µs per call (expected) | **18.38 µs per call** (10,000 calls, `edge_bench_esp32`), 604 B constants, no heap growth |
| White paper after two-point calibration | L ≈ 100 (by construction) | **L 100.0, a 0.0, b 0.0** on the rig (`cal=2pt`) |
| Texture model on a Raspberry Pi 4 | ≈ 40 ms (expected) | still not measured (Pi is future work) |

## 3. Changes in the system since the report

| Change | Details |
|---|---|
| TCS34725 gain 1X to **60X** | At 1X white paper gave only ~30 raw counts, too few for black/white calibration. At 60X white reads ~1,876 (red). The clear-channel gains are ratios and stay valid. Stored calibration: black 615 266 164, white 1876 1260 741. |
| **Wet-to-dry model in the rig firmware** | New command `WET <pressure>` (0.5-4 bar, the training range) / `WET OFF`. With `cal=2pt` each reading also carries `dry_L`, `dry_a`, `dry_b`, `dry_deltaE`. The model header is generated from the privately shared `allbardata.csv` and is gitignored; without it the firmware builds and `WET` replies that the model is missing. |
| JSON buffers raised | `StaticJsonDocument` 1024 B, output 640 B, MQTT buffer 768 B, so the longer readings are not dropped silently. |
| New JSON fields | `cal` (`2pt` / `clear`), `wet`, `dry_L`, `dry_a`, `dry_b`, `dry_deltaE`. The app parses and range-checks them (not stored in Room yet). `logger.py` logs them; `start_demo.bat` now writes `demo_trials_v3.csv`. |
| **Hex colour-code target in the app** | Controls, "Set from hex": `#1F4E79` is converted to Lab (sRGB, D65) and sent as `TARGET L a b`. The report and PPT still list colour-code targets as future work; now only **Pantone** is future work (its Lab values are licensed). |
| App tests | 48 unit tests pass (report says 46), lint 0 errors. |

## 4. Where the report and PPT now differ from reality

| Place | Says | Reality now |
|---|---|---|
| Report 5.3 table, PPT slide 17 | wet-to-dry latency "≈ 15 µs, expected" | 18.38 µs, measured |
| Report 3.5, 4.1 | TCS at `GAIN_1X` (12 Nov calibration) | sensor runs at `GAIN_60X`; 1X gains kept as ratios |
| Report 6 / PPT slide 18 | colour-code and Pantone targets: future work | hex codes work in the app; Pantone is future work |
| Report 4.2.1, PPT slide 15 | 46 app unit tests | 48 |
| Report abstract and conclusion | wet-to-dry model "for the ESP32" | now in the rig firmware and running (`WET` command) |

If asked, say: "The report was frozen before these last changes; the numbers on our reference sheet are the current measured values."

## 5. Hardware note from 2026-11-30

A loose DHT11 makes the ESP32 reboot every few seconds (`Interrupt wdt timeout on CPU1` inside the DHT library, which keeps interrupts off while it waits). Before the demo, check the DHT11 wires: `VCC` to `3V3`, `DATA` to GPIO 27, `GND` to `GND`. A healthy rig prints readings with `ambient_temp` and `humidity` every 3 s.
