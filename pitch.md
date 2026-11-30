# Pitch: Multi-Sensor IoT Framework for Textile Lab-Dip Testing

Spoken script for the SEE evaluation (CS2404, 1-2 December 2026). Team 11, RV University. Guide: Prof. Aishwarya Singh Gautam.
Shown with `Team11_LabDip_IoT_Final_Presentation.pptx` (20 slides). Slide changes are marked **[Slide N]**.

## Rubric check

The rubric (`IoT_Projects_SEE_Evaluation_50_Marks.xlsx`) gives no fixed time, but "within time" is part of the Presentation marks. Target: about 9.5 minutes including the demo, which leaves room for questions.

| Rubric criterion (marks) | Covered in this script |
|---|---|
| Problem Definition & Novelty (8) | Speaker 1: slides 3-6 (problem, objectives, literature gap, what is new) |
| Technical Implementation, IoT hardware + software (10) | Speaker 2: slides 7-10 (architecture, sensors, interfacing, design choices); Speaker 3: slide 11 (firmware, calibration, MQTT, app); Speaker 4: slides 12-14 |
| Working Demo & Results (10) | Speaker 3: live demo at slide 20; Speaker 5: slides 15-17 (tests, validated results) |
| Presentation (6) | Whole script: architecture explained on slide 7, block diagram walk-through, timing table below |
| Q&A (6) | "Likely questions and answers" at the end |
| Write-up (10) | Not part of the talk: see `writeup.md` (written in the first 20 minutes of the slot) |

## Novelty (8 marks: every speaker should be able to say these)

1. **Process-aware lab dip.** One record holds fabric colour **and** the conditions that change it (bath temperature, room temperature, humidity, light), every 3 s, tagged with a sample ID. Existing low-cost work measures colour only; ML work uses recipe parameters only.
2. **A cause, not just a verdict.** For a failed dip the system names the most likely cause (expected ΔE model + out-of-range flags), e.g. "bath below set point = 2.8 (normal 0.0 to 2.3)".
3. **Judge a dip before it dries.** A wet-to-dry colour model (35 terms, about 604 bytes) runs on the ESP32 itself; with `WET` on it publishes the predicted dry shade. Trained on 762 real swatches; error 13.10 down to 2.13 ΔE2000.
4. **Uneven dyeing is visible.** The camera's 3 × 3 levelness grid catches uneven dyeing that a single-spot colour sensor cannot see.
5. **True lightness from a ₹500 sensor.** Two-point black/white calibration at 60X gain: white paper reads L ≈ 100 instead of 55.
6. **Colour-independent texture recognition.** The YOLOv8n-cls model works on grayscale, so the dye colour cannot decide cotton / denim / wool / polyester.
7. **Cheap, honest and safe.** About ₹3,150 against a spectrophotometer costing many times more; no invented values (failed sensor = field left out); every command validated on a public broker; calibration only over the cable.

## Must know before the SEE (everyone)

| Item | Value |
|---|---|
| Reading interval | 3 s, median of 3 sensor reads |
| ΔE on the rig / app | CIE76 (cheap on the ESP32) |
| ΔE in camera + analysis | CIEDE2000 (never compare the two scales) |
| Bath alert | more than 2 °C from the `BATH` set point |
| Calibration | `CAL BLACK` + `CAL WHITE`, serial only, stored in flash; gain 60X; white L ≈ 100 |
| Current stored calibration | black 615 266 164, white 1876 1260 741 (raw counts) |
| Wet mode | `WET 1.0` (squeeze pressure 0.5-4 bar) / `WET OFF`; dry values only when `cal` = `2pt` |
| JSON extras | `cal` (`2pt` / `clear`), `wet`, `dry_L`, `dry_a`, `dry_b`, `dry_deltaE` |
| Texture model | 0.827 test accuracy, NCNN 5.6 MB, 5.5 ms per photo on the laptop |
| Wet-to-dry model | 2.13 ΔE2000 (was 13.10), 35 terms, ~604 B, on the ESP32 |
| Tests | 47 app unit tests + 3 Room tests pass, lint 0 errors, firmware compiles, camera 15/15 |
| Cost | ≈ ₹3,150 now (rig 2,100 + ESP32-CAM 650 + dye 400); Pi upgrade ≈ ₹9,850 extra |
| Data | conditions dataset is **synthetic** (say so); rig logs, camera log, allbardata, TextileClass-7 are real |
| Hex target | app Controls: type `#1F4E79`, "Set from hex": converted to Lab (sRGB, D65), sent as `TARGET L a b` |
| Future work | Raspberry Pi camera, Mosquitto + TLS, bath anomaly TinyML, defect classifier, Pantone targets, factory data |

**Where each part runs (the "is it edge AI?" answer):**

| Computation | Runs on |
|---|---|
| Lab, ΔE, PASS/FAIL, bath alert, wet-to-dry model | ESP32 (on the device) |
| Camera colour + levelness, texture model, analytics | local laptop (Raspberry Pi in future) |
| Cloud | only the MQTT broker, which relays small JSON results; no model runs there |

Before the SEE: check the rig runs the latest firmware (Serial Monitor start line ends with `..., CAL, WET`), the calibration shows `cal=2pt`, and re-run `CAPTURE` on the reference.

## Speakers and timing

| # | Speaker | Part | Slides | Time |
|---|---|---|---|---|
| 1 | Niharika K P | Opening, problem, objectives, literature, novelty | 1-6 | 1:15 |
| 2 | Nidhi Santosh Nayak | Architecture, requirements, cost, circuit | 7-10 | 1:30 |
| 3 | Priyadarshini Prasad | Implementation (firmware, calibration, MQTT, app) and live demo | 11, then 20 | 1:15 + 2:15 |
| 4 | Nischita M | Camera station, datasets, edge AI | 12-14 | 1:30 |
| 5 | Ganavi J | Testing, results, conclusion, future work, references | 15-19 | 1:30 |
| 1 | Niharika K P | Closing line after the demo | 20 | 0:15 |
| | | **Total** | | **about 9:30** |

Order follows the deck. If the evaluators are short on time, run the demo (Speaker 3, slide 20) right after slide 11 and continue with slide 12 afterwards. Set up the demo before the talk starts (see "Before the talk").

---

## Speaker 1: Niharika K P (slides 1-6, about 1:15)

**[Slide 1]**
Good morning. We are Team 11, and our project is a Multi-Sensor IoT Framework for Textile Lab-Dip Testing, under the guidance of Prof. Aishwarya Singh Gautam. I am Niharika, and with me are Nidhi, Nischita, Priyadarshini and Ganavi.

**[Slide 2]**
We will cover the problem, our architecture, the implementation, our datasets and edge AI, testing, results, and then a live demo.

**[Slide 3]**
In one sentence: a lab dip is judged on colour alone, while the conditions that change the colour are never recorded. We built a low-cost system that records them together. An ESP32 node measures colour, bath temperature, room temperature, humidity and light every three seconds, computes the colour difference, Delta E, on the device, and publishes it over MQTT to an Android app, laptop analytics and a camera station.

**[Slide 4]**
A lab dip is a small fabric sample dyed in the lab and approved against the buyer's shade before bulk dyeing. Its final shade depends on more than the recipe. A cold dye bath takes up less dye, so the shade comes out lighter. Extra light in the viewing box makes the sample read lighter. Humidity and room temperature shift it slightly.

**[Slide 5]**
So the problem is this: when a dip is rejected, nobody knows why, because colour and conditions are never linked. Spectrophotometers are too costly for small dyeing units. Waiting for a swatch to dry slows every correction round. And supervisors cannot see results remotely. Our six objectives are on the right, from the sensor node to edge AI.

**[Slide 6]**
Earlier work measures colour cheaply, like the TCS3200 colorimeter or smartphone photos, or predicts dye results with machine learning from recipe parameters. None of them records the measurement conditions of the dip itself. That is our novelty. First, colour, bath and room readings in one record, every 3 seconds. Second, for a failed dip we name the most likely cause, not just a fail. Third, a wet-to-dry model on the ESP32 itself, so a dip can be judged before it dries. And fourth, a camera levelness grid that catches uneven dyeing. All of this for about 3,150 rupees. Nidhi will show how it is built.

---

## Speaker 2: Nidhi Santosh Nayak (slides 7-10, about 1:30)

**[Slide 7]**
This is our architecture, in three IoT layers. The perception layer is the ESP32 sensor node and the ESP32-CAM camera station. The network layer is Wi-Fi and an MQTT broker. The application layer is the Android app, the Python analytics on the laptop, and our edge models.
Every part talks only through MQTT topics under rvu/team11/labdip. The rig publishes readings on data, receives commands on cmd, replies on ack, and announces online or offline on status. The camera result goes on cam. Because of this, each part can run alone or together.

**[Slide 8]**
For hardware we chose an ESP32 DevKit for built-in Wi-Fi. The TCS34725 reads fabric colour, the waterproof DS18B20 probe reads the dye bath, the DHT11 reads room temperature and humidity, and the BH1750 reads light. An SSD1306 OLED shows readings on the rig. The colour sensor sits in a light-sealed box so room light does not change the reading.
For software: Arduino C++ firmware, MQTT with PubSubClient, a Kotlin app with Jetpack Compose and Room, and Python with pandas, scikit-learn and statsmodels. Our non-functional targets are a 3-second latency, honest data, and validated commands.

**[Slide 9]**
The current system costs about 3,150 rupees: 2,100 for the sensor rig, 650 for the ESP32-CAM station and 400 for dye materials. These are estimates from typical online prices, not invoices. The future Raspberry Pi upgrade would add about 9,850 rupees.

**[Slide 10]**
Here is the circuit. The colour sensor, light sensor and OLED share the I2C bus on GPIO 21 and 22. The DHT11 is on GPIO 27, and the DS18B20 is on GPIO 4 with a 4.7 kilo-ohm pull-up. Priyadarshini will explain the firmware and the app.

---

## Speaker 3: Priyadarshini Prasad (slide 11, about 1:15)

**[Slide 11]**
The implementation has six modules. First, the sensor node. Every 3 seconds the firmware reads the colour sensor three times and takes the median, converts the colour to CIE Lab, and computes Delta E against the target using CIE76, which is cheap enough for a microcontroller. It also raises a bath alert when the bath is more than 2 degrees from the set point. A failed sensor leaves its field out, and with no colour reading nothing is published, so we never send invented values.
Second, calibration. We first used per-channel gains, but white paper only read L about 55. Now we do a two-point black and white calibration and raised the sensor gain to 60X, so white paper reads L about 100. Calibration works only over the serial cable, never over MQTT. And with the WET command, the rig also predicts the dry colour of a wet swatch on the device itself.
Third, the LabDip Monitor app: live Delta E with PASS or FAIL, trends, sample history, CSV export and rig controls. Every command is range-checked, both in the app and on the rig, because the broker is public.
Fourth, the laptop analytics, fifth the camera station, and sixth edge AI, which Nischita will cover. I will show all of this live at the end.

---

## Speaker 4: Nischita M (slides 12-14, about 1:30)

**[Slide 12]**
Our camera station uses an ESP32-CAM in the lid of the measurement box. It sends a photo over HTTP to the laptop, where OpenCV finds the fabric patch, corrects it against a white-paper photo with locked exposure, and reports Lab, Delta E 2000 and a 3 by 3 levelness grid on the cam topic. The app shows it as a camera card.
It works for colour and levelness, but we plan to replace it with a Raspberry Pi 4 and Pi camera, for two reasons. One, image quality: the ESP32-CAM gives soft, compressed 2-megapixel frames with a fixed lens. Two, it cannot run AI models: every photo goes to the laptop. The Pi could run the models on the station itself.

**[Slide 13]**
We used five datasets. Our conditions dataset of 60 samples is synthetic, generated with a fixed seed, and we always label it synthetic. Our own rig logged 4,190 real readings in the demo run, and our camera took 542 captures. For the models we used two real external datasets: allbardata from Jasper and Jasper 2025, with 762 swatches, and TextileClass-7, which is CC BY 4.0. We re-split the public data by garment and by batch, so test scores come only from samples the models never saw.

**[Slide 14]**
We trained two edge AI models. The first is a fabric texture classifier, YOLOv8n-cls, for cotton, denim, wool and polyester. It uses grayscale so the dye colour cannot decide the class, and it is exported to NCNN at 5.6 megabytes. It runs on the laptop now and on the Pi later.
The second is a wet-to-dry colour model: a degree-3 polynomial with 35 terms, only about 604 bytes of constants, running on the ESP32. A wet reading is normally 13.10 Delta E 2000 away from the dry shade; the model brings that down to 2.13. So the rig can give the dry shade right after rinsing, without waiting for the swatch to dry. Ganavi will present our testing and results.

---

## Speaker 5: Ganavi J (slides 15-19, about 1:30)

**[Slide 15]**
We tested every part. The firmware compiles for the ESP32 at 77 percent flash. The app passes 47 unit tests and 3 Room database tests on a Samsung A26, with zero lint errors. The camera self-check passes 15 out of 15. The wet-to-dry C code matches Python within 0.00002 Lab, and the NCNN texture model agrees with PyTorch on all 260 test photos.
For security: out-of-range commands get an error, calibration is refused over MQTT, and a QR label carrying a hidden command is rejected. When we unplug the rig, the app shows it offline in about 15 seconds, using the MQTT last will.

**[Slide 16]**
These are real readings from our demo run. Delta E drops to about zero after we capture the target, and jumps when a different fabric goes under the sensor. The bath trace is logged every 3 seconds, and no false bath alert was raised. The camera and the colour sensor agree on hue: 98 degrees and 101 degrees on the yellow swatch.
On the synthetic dataset, lighting and bath deviation drive Delta E, with linear regression reaching R squared 0.727. These numbers describe the simulation, not real dyeing.

**[Slide 17]**
For edge results: the texture model has 0.827 test accuracy and takes 5.5 milliseconds per photo on the laptop, measured. On a Pi 4 we expect about 40 milliseconds, and the wet-to-dry model about 15 microseconds on the ESP32. Those two are expected values, not yet measured on the boards.
To conclude: colour and process conditions are now in one record, the two-point calibration gives true lightness, the models run locally and not in the cloud, and the whole system costs about 3,150 rupees, a screening tool for small dyeing units. It does not replace a spectrophotometer for buyer approval.

**[Slide 18]**
Next, we want to move the camera station to a Raspberry Pi, run a local Mosquitto broker with TLS, add bath anomaly detection and a dyeing defect classifier, accept Pantone codes as targets (hex codes already work in the app), and collect real lab-dip data from Bengaluru dyeing units with a spectrophotometer comparison.

**[Slide 19]**
These are our references. Priyadarshini will now show the system live.

---

## Speaker 3: Priyadarshini Prasad, live demo (slide 20, about 2:15)

**[Slide 20]** Keep slide 20 on the screen. Hold the phone up or mirror it to the screen.

### Before the talk (set up during the previous team's turn)
1. Hotspot on; laptop and phone connected. Plug in the rig and the ESP32-CAM; the OLED shows `MQTT ok`.
2. Camera white-paper photo taken: `python camera/cam_capture.py --host <camera IP> --led --sample WHITE`.
3. Probe in the glass of water; bath set point sent from the app (rounded current reading), bath alert off.
4. Double-click `start_demo.bat` (logger window + camera window in auto mode, one photo every 10 s).
5. App open on the Live screen, badge shows Online, camera card visible.

### Demo steps and what to say

1. **Rig (15 s).** "This is the measurement box with the colour sensor and the camera. The probe in this glass stands in for the dye bath, and the room sensors are on the breadboard. The OLED and the app show the same reading, every 3 seconds, over MQTT."
2. **Target (20 s).** Reference swatch under the box. App: Rig controls, **Capture current colour as target**. "Delta E drops to about zero: this swatch is now our target shade."
3. **Test swatch (30 s).** Tap **Pause**, swap in a different shade, set Sample ID `S2`, tap **Set**, tap **Resume**. "We pause so the swap is never logged under the old sample. Delta E rises, and the app and the OLED show the verdict."
4. **Camera (20 s).** "The camera card updates by itself every 10 seconds with the camera's Lab value, Delta E 2000 and the levelness grid. This is a different Delta E scale from the rig, so we never compare the two numbers directly."
5. **Bath alert (20 s).** Hold the probe tip in your fist (or send a set point 3 °C below the reading). "When the bath is more than 2 degrees off the set point, the alert appears on the OLED and in the app."
6. **Room sensors (10 s).** Breathe on the DHT11; shine the phone torch on the BH1750.
6b. **Wet mode (optional, 20 s; needs `cal=2pt`).** In the Serial Monitor send `WET 1.0`, put a damp swatch under the box. "The rig now also publishes the predicted dry colour, dry_L, dry_a, dry_b and dry Delta E, computed by the model on the ESP32." Send `WET OFF` after.
7. **Data (20 s).** Show the logger window and the app Trend screen. "Every reading is logged on the laptop for analysis, and the trends are on the phone."

### If the demo fails
- No network: the rig still works alone. Show the OLED and send commands over USB in the Serial Monitor (115200 baud).
- App shows nothing: show the OLED and the logger window instead.
- Camera does not respond: skip step 4 and show a saved annotated photo from `images\`.
- Rig dead: play the demo video on slide 20: https://drive.google.com/file/d/1iIPVQAcBdZD6YNm0NP4YM7VNNqqH19HD/view?usp=sharing
  Say: "This is the recording of our end-to-end demo run, with the rig, broker, app, logger and camera running together."

---

## Speaker 1: Niharika K P, closing (slide 20, about 0:15)

So when a lab dip fails, our system tells you not just that it failed, but which condition most likely caused it, for about 3,150 rupees. Thank you. We are happy to take your questions.

---

## Likely questions and answers

Any speaker can answer; the suggested person is in brackets.

**1. This uses MQTT and a cloud broker. How is it edge AI? (Q&A; Technical Implementation) [Nischita]**
MQTT is only the transport. The broker passes messages; it runs no models. Lab, Delta E and the bath alert are computed on the ESP32, the wet-to-dry model is C code on the ESP32, and the texture model runs on the local laptop now and on the Pi later. Only results travel over MQTT. We also plan a local Mosquitto broker on the Pi so the system works fully offline.

**2. Why replace the ESP32-CAM if it already works? (Technical Implementation) [Nischita]**
Two reasons. Image quality: it is a 2 MP sensor with JPEG compression and a fixed lens, too soft for weave texture or QR labels. And no on-board AI: every photo goes to the laptop, so it is not really an edge device. A Pi 4 with the 8 MP Pi camera can run OpenCV, QR decoding and the NCNN model on the station itself.

**3. Why did you use a synthetic dataset? Are your analysis results real? (Problem Definition; Results) [Ganavi]**
We had no access to real lab-dip records with conditions attached, so we built a synthetic dataset of 60 samples from published practice to develop and test the analysis method. We always label it synthetic, and its numbers, like R squared 0.727, describe the simulation, not real dyeing. The rig readings, camera captures and the two external datasets are real. Real data from dyeing units is our future work.

**4. How did you calibrate the colour sensor? (Technical Implementation) [Priyadarshini]**
A two-point black and white calibration. We measure a matte black and white paper with CAL BLACK and CAL WHITE, and each raw channel is mapped between those two readings, then converted to XYZ and CIE Lab. White paper now reads L about 100 instead of 55. We raised the gain to 60X, and calibration is stored in flash and only allowed over the serial cable, so nobody on the public broker can change it.

**5. How accurate is your system? Can it replace a spectrophotometer? (Working Demo & Results) [Ganavi]**
No, it is a screening tool. The TCS34725 is a low-cost sensor calibrated against white paper, not certified colour standards, and we have not yet compared it with a spectrophotometer; that comparison is future work. What we measured: the camera and the colour sensor agree on hue, 98 and 101 degrees; the texture model has 0.827 test accuracy; the wet-to-dry model has 2.13 Delta E 2000 error.

**6. Why do the rig and the camera use different Delta E formulas? (Technical Implementation) [Priyadarshini]**
The ESP32 uses CIE76, which is a simple distance and cheap on a microcontroller. The laptop and the camera use CIEDE2000, which matches human perception better. The two scales are not comparable, so we never compare them directly, and each sensor's Delta E is measured only against a target captured by that same sensor.

**7. What does the system cost, and is that real? (Problem Definition & Novelty) [Nidhi]**
About 3,150 rupees for the current system: 2,100 for the sensor rig, 650 for the camera station and 400 for dye materials. These are estimates from typical Indian online prices, not invoices. The Pi upgrade would add about 9,850.

**8. What is new compared to existing work? (Problem Definition & Novelty) [Niharika]**
Existing low-cost work measures colour only, and machine-learning work uses recipe parameters. We record colour together with bath temperature, room temperature, humidity and light in one record, every 3 seconds, and give a likely cause for a failed dip. We also add a wet-to-dry model on the ESP32 so a swatch can be judged before it dries.

**9. The broker is public. Can anyone control your rig? (Technical Implementation) [Priyadarshini]**
Anyone can publish to the topic, so the rig trusts nothing. Every command argument is range-checked or whitelisted, for example BATH 200 is rejected with ERR, MQTT commands over 64 bytes are dropped, and calibration is refused over MQTT. The app drops malformed payloads, and the release build requires TLS. For real trials we plan Mosquitto with authentication and TLS.

**10. How do you know the readings are reliable? (Working Demo & Results) [Ganavi]**
Each reading is the median of three sensor reads, so one bumped read does not move Delta E. A failed sensor leaves its field empty instead of repeating old values. The app shows "Rig offline" within about 15 seconds through the MQTT last will, so old data is never shown as live. And we ran the whole system end to end, logging 4,190 real readings.

**11. How did you make sure the model accuracy is not inflated? (Results) [Nischita]**
We re-split the public data so near-identical samples are never in both training and test: by garment for the texture model and by dye batch for the wet-to-dry model. The 0.827 comes from 260 held-out photos of garments the model never saw. On our own camera photos we expect it to be lower until we retrain on them.

**12. How does the rig know a swatch is wet, and what pressure does it use? (Technical Implementation) [Priyadarshini]**
The operator sends `WET` with the squeeze pressure, for example `WET 1.0`, and `WET OFF` for dry swatches. The model was trained on swatches squeezed at 0.5 to 4 bar, so only that range is accepted. It only runs on the two-point calibrated scale, because it was trained on true Lab values. Our hand-wrung swatches are an approximation of a fixed squeeze pressure.

**13. Why did you raise the sensor gain to 60X? (Technical Implementation) [Priyadarshini]**
At 1X, white paper gave only about 30 raw counts out of 65,535, too few for a black/white calibration. At 60X white reads about 1,876 counts in red, still far from saturation. The old clear-channel gains are ratios, so they stay valid.

**14. What is levelness? (Problem Definition) [Nischita]**
How evenly the dye took up across the swatch. The camera splits the swatch into a 3 × 3 grid and compares each cell's colour with the whole patch in ΔE2000; any cell above 1.0 means uneven. Uneven dyeing is a real reason for rejecting a lab dip.

**15. Why do most camera captures read "uneven"? (Working Demo & Results) [Nischita]**
In the demo, 506 of 542 captures read uneven because the small swatch did not fill the ESP32-CAM's view, so part of the grid saw paper or shadow. That is one more reason for the Pi camera with a larger, focused view.
