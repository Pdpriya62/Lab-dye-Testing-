# Edge AI roadmap

Plan to turn the project from "IoT + laptop analysis" into an **edge AI** system: the models run on the devices (ESP32 and Raspberry Pi), not on the laptop or a cloud. Written 2026-11-22. Nothing here is built yet.

Today all ML runs on the laptop (`analyze.py`, `compare_live.py`), so the project is not edge AI yet.

## 1. Agreed hardware additions (no extra budget)

| Addition | Where | Purpose |
|---|---|---|
| **Raspberry Pi + Pi camera module** | replaces the ESP32-CAM as the camera station | better sensor, exact manual white balance / exposure with `picamera2`, uncompressed capture, runs the vision models |
| **QR code per sample** | printed label on each swatch, decoded by the Pi in the same photo (`cv2.QRCodeDetector`) | sends `ID <code>` to the rig automatically; closes the "QR codes" gap in the project description |

No pH sensor (dropped 2026-11-28). The dye is Kadam Pakka Rang, a household hot-water dye with salt and no soda ash, so pH is not a main process variable, and the bath (70-80 °C) is above a cheap probe's ~60 °C limit. Recipe in `dye_buying_guide.md`.

The ESP32 stays the sensor node. The Pi only does the camera and vision. They talk only through MQTT (no wiring between them):

```
ESP32 (TCS, BH1750, DHT11, DS18B20, OLED) --MQTT .../data--> broker
Pi + camera (photo, QR, Lab, levelness, AI) --MQTT .../cam----> broker --> app / laptop
Pi on QR decode --MQTT .../cmd "ID <code>"--> ESP32
```

### Pi camera notes
- Version not known yet. Find it with `rpicam-hello --list-cameras` (`libcamera-hello` on older OS): `ov5647` = v1, `imx219` = v2, `imx708` = v3 (`_wide` = v3 wide).
- Area seen with the lens about 8 cm above the fabric (current 8.5 cm box), from the datasheet fields of view, not measured:

  | Camera | Field of view | Area at 8 cm | Focus at 8 cm |
  |---|---|---|---|
  | v1 (OV5647) | 54° × 41° | ~8 × 6 cm | fixed focus, blurry |
  | v2 (IMX219) | 62° × 49° | ~9.7 × 7.3 cm | refocus the lens by turning it (lens tool) |
  | v3 standard (IMX708) | 66° × 41° | ~10.4 × 6 cm | no: closest focus 10 cm; raise the camera to ~12 cm (sees ~15.6 × 9 cm) |
  | v3 wide | 102° × 67° | ~20 × 11 cm | yes (closest 5 cm); sees the box walls |

- Focus matters for QR decoding; colour averaging tolerates blur.
- Swatch size: 18 × 10 cm for v2 or v3 wide in the current box; about 22 × 12 cm for v3 standard at 12 cm.
- The Pi camera has no flash. The box needs a constant white light (5 V LED strip or ring) aimed at the bounce card. Take a new `--flat` white reference after the change.
- Camera board is about 25 × 24 mm and fits the lid hole; the Pi stays outside the box on the ribbon cable.
- The ribbon cable is rated 80 °C (`AWM 20624 80C 60V VW-1`): keep it and the camera away from the 70-80 °C dye pot and its steam.
- The QR label (about 2 × 2 cm, in a corner of the view) sits on the fabric: mask it out of the colour, levelness and defect measurements.

## 2. Edge AI features

### On the ESP32 (TinyML, sensor node)
1. **Bath anomaly detection:** small model on the bath temperature stream (ramp, 70-80 °C hold, dips, drift). Flags trouble before the dip finishes; publishes `anomaly: true` and a score.
2. **On-device PASS/FAIL / expected ΔE:** export the existing regression or Random Forest to C with `m2cgen` or `emlearn`, so the rig predicts expected ΔE itself, without the laptop. Parked: it is trained on the synthetic dataset, so on the rig it would only reproduce the simulation.
12. **Wet-to-dry colour prediction** (the only model with real training data today). The swatch is measured wet, straight after the rinse, but the shade is judged dry. In `allbardata.csv` wet swatches read about 12-14 L darker than dry, a mean CIE76 difference of about 19. A small model takes wet Lab (+ squeeze pressure) and predicts dry Lab, so the rig can give the dry ΔE without waiting for the swatch to dry.
   - Data: `allbardata.csv` (section 6), 762 swatches, each with dry Lab and wet Lab at 4 squeeze pressures.
   - `wet_dry.py` (2026-11-28) validates the CSV (untrusted: columns, ranges, sample names), compares models with 5-fold CV grouped by batch (replicate swatches never sit in both train and test; a random split gives falsely good scores), writes `results/wet_dry_metrics.csv` and exports a polynomial model as plain C (`results/wet_dry_model.h`, gitignored). `test_wet_dry.py` compiles the header with gcc and checks it against Python.
   - Results, mean CIEDE2000 error (median, 90th percentile), wet Lab + pressure: no correction 13.10 (13.07, 18.62); linear 4.20 (3.83, 7.22); poly2 2.96; **poly3 2.13 (1.87, 3.86)**; small Random Forest (30 trees, depth 8) 2.22 (1.50, 3.67); large RF (300 trees) 2.09 (1.37, 3.52). Without pressure, poly3 2.24: pressure helps little.
   - Chosen for the ESP32: poly3, 35 terms, about 604 bytes of constants, no library. The small RF has a lower median but is far bigger. `edge_bench_esp32/` times it on the ESP32 (compiles: 20 % flash); ESP32 latency not measured yet.
   - Limit 1: the dataset is spectrophotometer Lab. The TCS34725 does not read true Lab (white paper reads L ≈ 55). The model applies to rig readings only after a true-Lab calibration: the black + white two-point fix (section 4) or paired swatches measured on a spectrophotometer (`data_collection_plan.md`). Until then, run it on camera Lab only for testing, and say so.
   - Limit 2: the dataset swatches were squeezed between rolls at a set pressure; our swatches are wrung by hand. Fix one squeeze method, record our own wet and dry Lab for every swatch (`dye_buying_guide.md` section 5) and check or fine-tune the model on those pairs.

### On the Raspberry Pi (vision + decision)
3. **Fabric defect classifier:** small CNN (MobileNet transfer learning; TFLite or ONNX Runtime) labels each photo `ok / uneven / stain / crease`. Replaces or backs up the fixed levelness threshold.
4. **Fabric texture recognition (camera only, colour ignored):** classes `cotton`, `denim`, `wool`, `polyester` (the 4 demo fabrics, decided 2026-11-28). No own training dataset: pre-train on public close-up fabric photos (Fabrics dataset, Kampouris et al., ECCV 2016; KTH-TIPS2-b as backup), then **enrolment** at demo start: 3 photos per fabric in the box. The model turns each photo into a feature vector; a new photo gets the label of the closest enrolled fabric, or `unknown` below a similarity threshold. Enrolment removes most of the gap between public photos and our Pi camera. Grayscale input, so dye colour cannot decide the class. Needs a camera that focuses at box distance (not v1 at 8 cm). Report public test-split accuracy separately from the demo, which is only a demo.
   - **Main model (decided 2026-11-29): Ultralytics YOLOv8n-cls exported to NCNN** for the Raspberry Pi 4 Model B. `camera/texture_capture.py` saves grayscale 320 × 320 centre squares to `texture_raw/<fabric>/<session>/`; `camera/texture_yolo.py split` puts each session wholly in train or val (s1 train, s2 val: one swatch per fabric, so two sessions with different area, angle and light); `train` fine-tunes the ImageNet `yolov8n-cls.pt` (colour jitter off, flips, scale, erasing); `export` writes `best_ncnn_model/` (5.6 MB); `predict` runs on files, a webcam or `--picamera`, `unknown` below `--thresh 0.6`.
   - Trained with the **laptop webcam for now** (640 × 480, fixed focus: hold the fabric where the sharpness value is green). Retrain with Pi camera photos once the camera is known: the webcam and the Pi camera see texture differently.
   - Trained 2026-11-29 on the public **TextileClass-7** dataset (Mendeley Data, CC BY 4.0: credit it), only Cotton / Denim / Polyester / Wool, all its splits pooled and re-split by garment (`texture_yolo.py import`: its own split put burst photos of one garment in train and test). 40 epochs, 34 min on the laptop CPU. **Held-out test top-1 0.827** (260 photos; cotton 0.90, denim 0.86, polyester 0.81, wool 0.71; wool most often taken for denim or polyester); best validation 0.846. NCNN export agrees with PyTorch on 260/260; 5.5 ms per photo on the laptop. Public phone photos, not our box: accuracy on the Pi camera is unknown until tested. Handover package for the Pi: `dist/pi_texture.zip` (8 MB, gitignored; model, scripts, `MODEL_INFO.txt`, `camera/pi_texture_handover.md`).
   - The enrolment model (`camera/texture.py`) stays as the fallback for a fabric that was not trained.
5. **Learned colour correction:** regression from camera RGB to Lab, trained on reference swatches (better than white-paper division alone).
6. **Sensor fusion + cause model:** move the expected-ΔE and likely-cause logic of `compare_live.py` onto the Pi; add the recipe variables (dye dose, salt, time, DyFix) as features.
7. **Early outcome prediction:** predict the final ΔE from the first minutes of bath temperature plus dye dose, salt and DyFix, so a bad dip can be stopped early.
8. **Recipe correction recommender:** turn ΔL, Δa, Δb plus conditions into dyer language in the units actually dosed ("too light: add 1 tsp stock per 250 mL, hold at 75 °C 5 min longer").

### System parts that make it truly edge
9. **Offline operation:** Mosquitto on the Pi as the local broker (username, password, TLS). Rig, Pi and app keep working with no internet. Also fixes the public-broker security hole.
10. **Data collection pipeline:** the Pi stores every photo, reading and label in SQLite, with a labelling step (PASS/FAIL, defect type). The real bottleneck: the conditions-to-ΔE dataset is synthetic and only 60 samples (`allbardata.csv` is real but has no recipe or bath conditions, see section 6). See `data_collection_plan.md` and `dye_buying_guide.md`.
11. **Edge metrics:** for every model report inference latency, model size, RAM used, accuracy vs the laptop version, and power if measurable. Without these numbers it is not credible as edge AI.

### Minimal credible set
Items **12, 4, 1, 3, 6, 9, 10, 11**: every device runs its own model, the system works offline, and there are measured edge numbers.

Order (2026-11-28): 12 first (real data already in hand), with the TCS two-point calibration it needs; then 1 (bath anomaly, bath temperature only), 9 (Mosquitto), 11 (metrics for every model), 3 and 10 (defect classifier and the data pipeline). Item 6 runs on the synthetic dataset until real dips exist, and must be labelled that way.

## 3. Target from a colour code or Pantone code
Today the target is set with `CAPTURE` (measure a physical standard) or `TARGET L a b`. Planned: also accept a colour code instead of a physical target sample.

- **Where:** the app (and `cam_capture.py` / `compare_live.py` as `--target-hex` / `--target-code`) converts the code to Lab and sends the existing `TARGET L a b` command. No firmware change: the 64-byte limit and the `RigCommands` / `runCommand()` range checks stay as they are.
- **Hex `#RRGGBB`:** sRGB to CIE Lab (D65, 2°), the same maths as `srgb_to_lab` in `camera/cam_capture.py` and the inverse of `lab_to_rgb` in `android-app/tools/fake_rig.py`. Validate: exactly 6 hex digits.
- **Pantone (TCX / TPX textile codes):** Pantone Lab values are licensed, so the repo does not ship a Pantone library. The team fills a local `shade_library.csv` (`code,L,a,b,source`) from its own licensed source (Pantone book or Pantone Connect). Treat the file as untrusted: check columns, L 0-100, a and b -128 to 128, unique codes. Free online "Pantone to hex" lists are approximations: do not use them as a standard.
- **Limit 1:** `CAPTURE` works because the same sensor measures the target and the sample, so sensor errors cancel. A code is an absolute Lab value, so ΔE against it is only meaningful after the TCS true-Lab calibration (section 4, black + white reference) or on the calibrated camera.
- **Limit 2:** a hex code is a screen colour; some deep dye shades lie outside sRGB. Pantone TCX Lab is measured under D65/10°, our conversion uses D65/2°: a small but real mismatch.

## 4. Other software-only ideas (from the same brainstorm)
- **Fastness rating:** photograph a swatch before and after washing/rubbing; map ΔE to the ISO 105-A02 grey-scale grade (1-5). Approximate, not certified.
- **Metamerism check:** measure the same swatch under two light sources (camera flash vs phone torch / room light); large ΔE between them = shade changes with light.
- **TCS lightness fix:** add a black reference to the white one (two-point calibration) so the TCS reads true L instead of ~55 on white. Now a prerequisite for item 12 and for colour-code targets (section 3).
- **Bath process score:** ramp rate, hold time at set point, time out of tolerance, as one score per sample.
- **Telegram bot alerts** for bath alerts and FAIL results.
- **Weave density:** FFT of a close-up photo gives threads per cm (best with the Pi camera's adjustable focus).
- **Dye exhaustion:** camera on a clear vial of dye liquor; fading colour over time = exhaustion %.

## 5. Tools (all free)
| Tool | Use |
|---|---|
| `emlearn`, `m2cgen` | scikit-learn models to C for the ESP32 |
| TFLite Runtime, ONNX Runtime | CNN inference on the Pi |
| Edge Impulse (free tier) | train + deploy to both ESP32 and Pi |
| `picamera2` | Pi camera capture with locked exposure / white balance |
| OpenCV (`cv2.QRCodeDetector`) | QR decoding, existing patch detection in `camera/cam_capture.py` |
| Mosquitto | local MQTT broker on the Pi |

Speed guide: a Pi 3 runs a small MobileNet at roughly 1-3 frames per second; a Pi 4 / 5 is much faster. Rough estimate, not benchmarked.

## 6. Datasets
### Real dataset received: `allbardata.csv` (wet/dry colour, squeeze-roll dyeing)
Shared with the team by email by the author of the paper on predicting dry colour coordinates from wet-state data in squeeze-roll dyeing (*Fibers* 2025, [doi 10.3390/fib13040047](https://doi.org/10.3390/fib13040047)). Real measured data, not ours: cite the paper and credit the author wherever it is used. It is gitignored: do not put it in the public repo until the author agrees.

- 3048 rows = 762 swatches × 4 squeeze pressures (0.5, 1, 2, 4; unit not in the file, likely bar: check the paper). No missing values.
- Columns: unnamed row index (restarts at 0 for each pressure block), `sample`, dry `L,a,b`, `pressure`, wet `W-L,W-a,W-b`. Dry Lab is identical across the 4 pressures of a swatch.
- `sample` = batch code + `_` + swatch number, e.g. `092419B1_1`. 49 batch codes that look like dates (2018-2021; batch `091919` uses `-` instead of `_`); most batches have 15 swatches in 3 groups of 5 near-identical replicates. Meaning of the `d` prefix and the fabric / dye used: check the paper.
- Wet is darker and more saturated than dry: mean wet-minus-dry ΔL −13.9 at 0.5, −12.0 at 4; mean CIE76 wet-vs-dry 19.8 at 0.5, 18.1 at 4.
- No recipe, bath temperature, humidity, light or PASS/FAIL. So it does **not** replace `sample_results.csv` for `analyze.py` or `compare_live.py` (conditions to ΔE). It is used alongside it, for item 12.
- Label in docs, paper and slides: "real, external (paper author)", separate from "synthetic" and from our own rig data.

### Public datasets to pre-train on
| Dataset | Use | Link |
|---|---|---|
| ZJU-Leaper (~98,777 images) | defect classifier pre-training | [site](https://nico-zck.github.io/zju-leaper), [Roboflow](https://universe.roboflow.com/fabric-defect/zju-leaper) |
| TILDA (~3,200 images, 8 defect types) | defect classifier | via Roboflow; see [comparison paper](https://www.di.ubi.pt/~hugomcp/doc/carrilho_as_2024.pdf) |
| FabriD (2,407 images) | defect classifier | [Mendeley](https://data.mendeley.com/datasets/vncdwps24r) |
| AITEX (245 images, 7 fabrics) | defect classifier | via [Mendeley](https://data.mendeley.com/datasets/663j22s43c/3) (official download not confirmed) |
| SpecTex (60 textile hyperspectral images, CC BY-NC-SA) | camera colour-correction testing | [UEF](https://sites.uef.fi/spectral/spectex-hyperspectral-texture-image-database/) |
| Munsell matt chip spectra (1,269 chips) | true Lab references for calibration | [UEF](https://sites.uef.fi/spectral/?p=405) |
| Sharma CIEDE2000 test data | verify `de2000()` in `compare_live.py` and `cam_capture.py` | [Rochester](http://www2.ece.rochester.edu/~gsharma/ciede2000/) (link not re-checked) |

These defect datasets cover weaving/knitting defects (holes, broken threads), not dyeing defects (uneven, stain, shade bar): pre-train on them, fine-tune on our own dyed-swatch photos.

No public lab-dip recipe + outcome dataset was found. Papers that built their own (ask the authors for data):
- 762 wet/dry colour samples, *Fibers* 2025: [doi 10.3390/fib13040047](https://doi.org/10.3390/fib13040047). Received 2026-11-28 as `allbardata.csv` (above).
- 343 reactive-dyed cotton samples with spectral data: [ResearchGate](https://www.researchgate.net/publication/348302775_Dyeing_recipe_prediction_of_cotton_fabric_based_on_hyperspectral_colour_measurement_and_an_improved_recurrent_neural_network)

## 7. To-do (edge AI, 2026-11-28)
### Prerequisites
- [ ] Pi model and camera version (`rpicam-hello --list-cameras`): decides focus, box height, `picamera2` setup
- [ ] Constant white LED light in the box; new `--flat` white reference
- [ ] Port `camera/cam_capture.py` from HTTP fetch to `picamera2`
- [x] TCS black + white two-point calibration in the firmware (2026-11-29; `CAL BLACK` / `CAL WHITE`, JSON `cal`)
- [ ] Run it on the rig; then app support for `cal` (parser, Room v2, CSV)

### Models
- [x] Item 4 texture: `camera/texture_train.py` (laptop: fine-tune MobileNetV3-Small, export ONNX), `camera/texture.py` (Pi: enrol + classify with ONNX Runtime), `camera/test_texture.py` (2026-11-28; ImageNet-only model exported, 3.7 MB; not yet run on real fabric photos or on the Pi)
- [x] Item 4 YOLO: `camera/texture_capture.py`, `camera/texture_yolo.py` (split, train, NCNN export, predict) (2026-11-29)
- [x] Item 4 YOLO: trained on TextileClass-7 (test top-1 0.827), NCNN exported, Pi package `dist/pi_texture.zip` (2026-11-29)
- [ ] Item 4 YOLO: test on our 4 real swatches; retrain with Pi camera photos (handover section 4)
- [ ] Item 4 YOLO: copy `best_ncnn_model/` to the Pi 4 (64-bit Raspberry Pi OS, `pip install ultralytics ncnn`), measure ms per photo; retrain on Pi camera photos
- [ ] Item 4 enrolment fallback: optionally fine-tune on the Fabrics dataset, keep only the 4 classes (split by garment)
- [ ] Item 4: `texture`, `texture_conf` in the `.../cam` payload, `camera_log.csv`, app `CameraRepository` + camera card, docs
- [x] Item 12 wet-to-dry: `wet_dry.py` + `test_wet_dry.py`, poly3 model exported to C (2026-11-28)
- [x] Item 12: ESP32 latency measured: 18.38 µs per call, 604 B (2026-11-30)
- [x] Item 12: in the rig firmware (`WET`, `dry_*` fields), app parser, `fake_rig.py`, `logger.py` (2026-11-30)
- [ ] Item 12: check on our own wet/dry swatch pairs
- [ ] Item 1 bath anomaly: needs real bath-temperature logs from Kadam dyeing first (`sensor_readings.csv` has no fault labels to test against), `emlearn` model on the ESP32, `anomaly` field (+ app, `fake_rig.py`, `logger.py`, docs)
- [ ] Item 3 defect classifier: pre-train on ZJU-Leaper / TILDA, enrol or fine-tune on our own uneven / stain swatches
- [ ] Item 6 cause model on the Pi (synthetic dataset until real dips exist, labelled so)
- [x] QR decode: `camera/qr.py` (decode, ID check same as firmware, `ID <code>` over MQTT, label mask) + `camera/test_qr.py` (2026-11-28)
- [ ] QR: use `qr_mask()` in colour, levelness and texture when `cam_capture.py` moves to `picamera2`; test with printed labels on the Pi camera

### System
- [ ] Item 9: Mosquitto on the Pi with auth + TLS; move rig, app and scripts to it
- [ ] Item 10: SQLite store on the Pi for photos, readings, labels
- [x] Item 11 tools: `edge_bench.py` (Pi/laptop: size, latency, peak RAM to `results/edge_metrics.csv`), `edge_bench_esp32/` (2026-11-28). Laptop texture: 3.72 MB, 16.5 ms per photo (9 tiles), peak RAM 159 MB
- [ ] Item 11: run both on the real devices (Pi, ESP32) and put the numbers in the paper
- [x] Hex colour-code target in the app (2026-11-30): Controls, "Set from hex", converted with `hexToLab()` and sent as `TARGET L a b`
- [ ] Pantone target (needs a licensed `shade_library.csv`); hex/code target in `cam_capture.py` / `compare_live.py`
- [ ] Paper and slides: edge AI section with the measured numbers; data labelled synthetic / real external / real own

## 8. Open decisions
- Pi: **Raspberry Pi 4 Model B** (2026-11-29). Camera version still unknown (v1 OV5647, v2 IMX219, v3): decides focus and the `picamera2` setup.
- Colour-code target: app only, or also the Python scripts.
- Permission from the `allbardata.csv` author to publish the file or derived models in the public repo.
