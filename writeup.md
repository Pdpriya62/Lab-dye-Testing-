# Write-up: Multi-Sensor IoT Framework for Textile Lab-Dip Testing

## Rubric check (read before the exam)

The rubric (`IoT_Projects_SEE_Evaluation_50_Marks.xlsx`, criterion 1, 10 marks) says the write-up is done **in the first 20 minutes of the project slot** and must contain: **Abstract, block diagram, components, flowchart/algorithm, conclusion & Results**. For 9-10 marks all sections must be present and correct, with complete diagrams and results. This file uses exactly those sections, sized to be written by hand in about 20 minutes. Practise copying the two diagrams.

| Rubric item | Section below |
|---|---|
| Abstract | 1. Abstract |
| Block diagram | 2. Block Diagram |
| Components | 3. Components |
| Flowchart / algorithm | 4. Flowchart / Algorithm |
| Conclusion & Results | 5. Conclusion & Results (Results first, then Conclusion) |

Time plan: Abstract 3 min, Block diagram 4 min, Components 3 min, Flowchart 5 min, Results and Conclusion 4 min, check 1 min.

**Know by heart (do not copy, use while writing):** 3 s cycle, median of 3 reads · ΔE CIE76 on the rig, CIEDE2000 in camera/analysis (never compare) · bath alert ±2 °C · two-point calibration `CAL BLACK`/`CAL WHITE` at 60X gain, white L ≈ 100 (was 55) · `WET 1.0` gives dry_L/a/b on the ESP32 (only with cal=2pt) · texture 0.827 · wet-to-dry 13.10 → 2.13 ΔE2000 · cost ≈ ₹3,150 · conditions dataset is **synthetic** · Raspberry Pi camera = future work.

Novelty also earns marks under "Problem Definition & Novelty" (8): write the four novelty lines at the end of the Abstract.

---

**Title:** Multi-Sensor IoT Framework for Textile Lab-Dip Testing
**Team 11**, Internet of Things [CS2404], RV University. Guide: Prof. Aishwarya Singh Gautam.
Niharika K P (1RUA25CSE0292), Nidhi Santosh Nayak (1RUA25CSE0291), Nischita M (1RUA25CSE0297), Priyadarshini Prasad (1RUA25CSE0348), Ganavi J (RVUN26CSE602).

## 1. Abstract

A lab dip is a small fabric swatch dyed to a buyer's target shade before bulk dyeing. When a dip is rejected the cause is usually guessed, because the conditions that change the shade (dye-bath temperature, light at measurement, room humidity) are not recorded next to the colour reading, and spectrophotometers are too costly for small dyeing units.

We built a low-cost IoT framework that records them together. An ESP32 node reads fabric colour (TCS34725), bath temperature (DS18B20), room temperature and humidity (DHT11) and light (BH1750) every 3 s, converts colour to CIE Lab with a two-point black/white calibration, computes the CIE76 colour difference ΔE against the target, raises a bath alert, and publishes one JSON record over MQTT. The LabDip Monitor Android app shows live ΔE with PASS/FAIL and sends validated commands to the rig. Laptop Python scripts log trials and find which condition drives ΔE. An ESP32-CAM station measures colour and levelness from photos. Two edge AI models were trained: a wet-to-dry colour model that runs on the ESP32 (error 13.10 to 2.13 ΔE2000) and a YOLOv8n-cls fabric texture model (test accuracy 0.827). Estimated hardware cost: about ₹3,150.

**Novelty**
1. Colour and the dyeing/measurement conditions (bath, room temperature, humidity, light) in one record every 3 s, which earlier low-cost colour or ML work does not record.
2. A likely cause for each failed dip (expected ΔE + out-of-range flags), not just PASS/FAIL.
3. Dry shade predicted from a wet swatch on the ESP32 itself, so a dip can be judged before it dries.
4. Camera levelness grid catches uneven dyeing; two-point calibration gives true lightness from a low-cost sensor; total cost about ₹3,150.

## 2. Block Diagram

Three IoT layers. All parts talk only through MQTT topics under `rvu/team11/labdip/`.

```
 PERCEPTION LAYER                     NETWORK LAYER              APPLICATION LAYER
 ----------------                     -------------              -----------------
 TCS34725 (colour)  --I2C--+
 BH1750 (light)     --I2C--+
 SSD1306 OLED       <-I2C--+--> ESP32   --Wi-Fi-->  MQTT broker  --data-->  LabDip Monitor app
 DHT11 (room T, RH) --GPIO27-+   (Lab, ΔE,          (HiveMQ)      <--cmd--   (live ΔE, PASS/FAIL,
 DS18B20 (bath T)   --GPIO4--+   bath alert,        topics:       --ack-->    trends, samples,
                                 wet-to-dry model)  data, cmd,    --status->  rig controls)
                                                    ack, status,
 ESP32-CAM (photo) --HTTP--> Laptop: OpenCV  --cam-->  cam        --data-->  Laptop Python:
                             (Lab, ΔE2000,                                   logger, analysis
                              3x3 levelness)                                 (OLS/ANOVA, RF),
                                                                             live comparison,
                                                                             texture model (NCNN)
```

Topics: `data` (JSON reading every 3 s), `cmd` (commands to the rig, max 64 bytes), `ack` (OK/ERR replies), `status` (retained online; offline by MQTT last will), `cam` (camera result).

## 3. Components

**Hardware**

| Component | Purpose | Interface |
|---|---|---|
| ESP32 DevKit V1 | controller, Wi-Fi, on-device Lab, ΔE and wet-to-dry model | - |
| TCS34725 | fabric colour (R, G, B, clear), gain 60X | I2C (GPIO 21/22) |
| DS18B20 waterproof probe + 4.7 kΩ | dye-bath temperature | 1-Wire (GPIO 4) |
| DHT11 | room temperature and humidity | GPIO 27 |
| BH1750 | illuminance (lux) | I2C |
| SSD1306 0.96" OLED | readings and alert on the rig | I2C |
| Light-sealed measurement box | keeps room light off the sample | - |
| ESP32-CAM (OV2640) | camera station photo | HTTP to laptop |
| Android phone | LabDip Monitor app | MQTT |

**Software:** Arduino C++ firmware (PubSubClient, ArduinoJson); MQTT broker (HiveMQ public; Mosquitto planned); Kotlin + Jetpack Compose + Room app; Python (pandas, scikit-learn, statsmodels, OpenCV, Ultralytics YOLOv8, NCNN).

**Estimated cost:** sensor rig ₹2,100 + ESP32-CAM station ₹650 + dye materials ₹400 = **₹3,150** (estimates from online prices, not invoices). Future Raspberry Pi 4 camera upgrade about ₹9,850 extra.

## 4. Flowchart / Algorithm

**Algorithm: one 3-second cycle of the sensor node**

1. Start: connect Wi-Fi and MQTT; publish `online` on status (last will `offline`); load calibration from flash.
2. If a command arrived (serial or MQTT): validate the argument range, run it (ID, CAPTURE, TARGET, BATH, FABRIC, DYE, CONC, PAUSE, RESUME, WET), reply OK/ERR on ack. CAL is accepted only over serial.
3. If paused, skip to step 10.
4. Read TCS34725 three times; take the median of each channel.
5. If no colour reading or a channel is saturated: publish nothing, go to step 10.
6. Calibrate each channel: ρ = (c − c_black) / (c_white − c_black). Convert linear RGB to XYZ (D65) to CIE Lab.
7. ΔE (CIE76) = √(ΔL² + Δa² + Δb²) against the target (set by CAPTURE or TARGET L a b). If WET is on and cal = 2pt: dry Lab = wetToDry(L, a, b, pressure) (35-term polynomial on the ESP32) and dry ΔE against the target.
8. Read DS18B20, DHT11, BH1750. A failed sensor's field is left out. Bath alert = |bath − set point| > 2 °C.
9. Show on OLED; publish one JSON record on `data`.
10. Wait until 3 s have passed; go to step 2.

**Flowchart**

```
        [ Start ]
            |
  [ Connect Wi-Fi + MQTT, load calibration ]
            |
  +-------> < Command received? > --yes--> [ Validate, run, reply on ack ]
  |         | no                                     |
  |         +<---------------------------------------+
  |         |
  |     < Paused? > --yes-------------------------------+
  |         | no                                        |
  |  [ Read TCS x3, median ]                            |
  |         |                                           |
  |  < Valid colour? > --no-----------------------------+
  |         | yes                                       |
  |  [ Calibrate -> XYZ -> Lab, ΔE vs target ]          |
  |         |                                           |
  |  < WET on? > --yes--> [ dry Lab + dry ΔE (model) ]  |
  |         | no                    |                   |
  |         +<----------------------+                   |
  |         |                                           |
  |  [ Read bath, room T/RH, light; bath alert ]        |
  |         |                                           |
  |  [ OLED + publish JSON on data ]                    |
  |         |                                           |
  +----[ wait 3 s ]<------------------------------------+
```

## 5. Conclusion & Results

**Results** (from the end-to-end demo run, 13 Nov 2026, and model tests)

- Rig, broker, app, logger and camera station ran together: **4,190 real readings** at 3 s intervals and **542 camera captures**.
- ΔE drops to about 0 after CAPTURE on the reference and rises when a different fabric is placed; the app turns this into PASS/FAIL.
- Bath trace logged every 3 s; the bath stayed within ±2 °C and no false bath alert was raised. With the rig unplugged, the app showed "Rig offline" in about 15 s.
- Calibration: white paper reads **L ≈ 100** (was 55 before the two-point calibration). Camera and colour sensor agree on hue (**98° vs 101°**).
- Wet-to-dry model on the ESP32 (604 bytes, 35 terms): mean error **13.10 to 2.13 ΔE2000** (762 real swatches, Jasper & Jasper 2025).
- Texture model (YOLOv8n-cls, NCNN 5.6 MB): test accuracy **0.827** on held-out garments; 5.5 ms per photo on the laptop.
- Conditions analysis on the **synthetic** dataset (60 samples): lighting and bath deviation drive ΔE; Linear Regression R² 0.727 (simulation, not real dyeing).
- Tests: firmware compiles (77 % flash), 47 app unit tests + 3 Room DAO tests pass, lint 0 errors, camera self-check 15/15; out-of-range commands rejected, CAL refused over MQTT, QR command injection rejected.

**Conclusion**

The system records fabric colour together with the bath and room conditions that change it, computes ΔE on the device, and streams it over MQTT to an app, analytics and a camera station. Models run on the ESP32 and the local laptop; MQTT only carries the results. At about ₹3,150 it is a screening tool for small dyeing units that explains why a dip failed; it does not replace a spectrophotometer for buyer approval. Limits: low-cost sensor not yet compared with a spectrophotometer, synthetic conditions dataset, public broker. Future work: Raspberry Pi 4 camera station, Mosquitto with TLS, bath anomaly TinyML, defect classifier, Pantone targets (hex codes already work in the app), real data from Bengaluru dyeing units.
