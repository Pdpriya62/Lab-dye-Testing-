# Multi-Sensor IoT Framework for Textile Lab-Dip Testing: Claude instructions

Team 11 college IoT project. An ESP32 rig measures fabric colour and dyeing conditions, computes ΔE against a target shade and publishes JSON over MQTT. Laptop scripts log and analyse the data; the LabDip Monitor Android app shows it and sends rig commands. A camera station measures colour and levelness from photos.

The Android app has its own rules in `android-app/CLAUDE.md`: read it before touching anything in `android-app/`.

## Read first
- `README.md`: file list, MQTT topics, hardware, calibration, quick start
- `explanation.md`: how the whole system works end to end (keep it current)
- `demo.md`: wiring, firmware upload, commands, demo script, troubleshooting
- `classroom_demo.md`, `pitch.md`, `poster/`: demo and presentation material
- Planned upscale (mostly not built yet; to-do in `edge_ai.md` section 7): `edge_ai.md`, `data_collection_plan.md`, `dye_buying_guide.md`

If code and docs disagree, ask before changing either.

## Layout
| Path | What |
|---|---|
| `lab_dip_esp32/lab_dip_esp32.ino` | ESP32 firmware: TCS34725, BH1750, DHT11, DS18B20, SSD1306; Lab + CIE76 ΔE; MQTT; serial/MQTT commands via `runCommand()` |
| `pin_check/pin_check.ino` | wiring test sketch |
| `camera/esp32cam_capture.ino` | ESP32-CAM photo server (to be replaced by the Pi camera, see `edge_ai.md`) |
| `camera/cam_capture.py` | OpenCV patch detection, white reference (`--flat`), Lab, ΔE2000, levelness grid, `--mqtt`, `--loop`, `--every N` |
| `camera/test_cam_capture.py` | self-check on synthetic photos |
| `camera/texture.py`, `camera/texture_train.py`, `camera/test_texture.py` | texture recognition (cotton / denim / wool / polyester): ONNX embedding + 3-photo enrolment; training/export on the laptop; self-check |
| `camera/texture_capture.py`, `camera/texture_yolo.py` | YOLOv8n-cls texture model: capture (webcam / `--picamera`), split by session, train, NCNN export for the Pi 4, predict |
| `camera/qr.py`, `camera/test_qr.py` | sample QR decode, ID check (firmware rule), `ID <code>` over MQTT, label mask; self-check |
| `wet_dry.py`, `test_wet_dry.py` | wet-to-dry model on `allbardata.csv`, batch-grouped CV, C header export (gitignored); self-check compiles the header with gcc |
| `edge_bench.py`, `edge_bench_esp32/` | edge metrics: Pi/laptop texture latency, size, RAM; ESP32 wet-to-dry timing sketch |
| `logger.py` | MQTT `data` topic to `trials_real.csv` |
| `generate_labdip_data.py` | **synthetic** dataset (`sample_results.csv`, `sensor_readings.csv`), `SEED = 42` |
| `analyze.py` | correlation, OLS/ANOVA, LR + RF (5-fold CV), PASS/FAIL classifier, permutation importance, output in `results/` |
| `compare_live.py` | live/replay comparison vs dataset (CIEDE2000), expected ΔE, flags, likely cause, output `compared_log.csv` |
| `start_demo.bat` | demo launcher |
| `android-app/` | LabDip Monitor app (Kotlin, Compose) |
| `ieee paper/` | LaTeX paper (untracked) |

MQTT topics (broker `broker.hivemq.com:1883`): `rvu/team11/labdip/data`, `/cmd`, `/ack`, `/status` (retained `online`, last will `offline`), `/cam`.

## Rules
### Data honesty
- `sample_results.csv` and `sensor_readings.csv` are synthetic: always label them synthetic in docs, the paper and slides.
- Firmware publishes only real values: no colour reading = no message; a failed sensor = field left out. Never fill in old or fake values.
- `trials_real.csv` readings from before 2026-11-12 use the old TCS settings (`GAIN_4X`, `CAL` = 1.0): never mix them with newer readings. Its first rows look like `fake_rig.py` output (e.g. `S258`, bath 119.7 °C): check before using it as real data.
- `allbardata.csv` is real external data (762 swatches, dry + wet Lab at 4 squeeze pressures), shared by email by the author of the *Fibers* 2025 wet-to-dry paper (doi 10.3390/fib13040047). Label it "real, external", cite and credit it; gitignored, never commit it or publish it without the author's permission. It has no recipe or conditions: it does not replace `sample_results.csv`. Treat it as untrusted input (validate columns and ranges). Validate models on it with CV grouped by batch (`sample` before `_`).
- TextileClass-7 (`datasets_ext/`) is CC BY 4.0: credit it wherever the texture model is shown. Its own train/test split leaks burst photos of one garment: always use `texture_yolo.py import` (re-split by garment).
- Texture model: report accuracy on the public dataset's held-out garments separately from the demo; 4 enrolled demo fabrics are a demo, not a measured accuracy. Training must stay colour-blind (grayscale) and split by garment, never by crop.
- Readings with `cal` = `clear` and `cal` = `2pt` are different scales: never mix them (`logger.py` refuses to append to a CSV with the older header). Rows without a `cal` column are `clear`.
- Two ΔE scales: firmware, OLED, app and `trials_real.csv` use CIE76; `compare_live.py`, `sample_results.csv` and `cam_capture.py` use CIEDE2000. Never compare them directly.

### Firmware
- Calibration constants `CAL_R = 1.0`, `CAL_G = 1.585`, `CAL_B = 2.708` (white paper, 2026-11-12, measured at `GAIN_1X`; ratios, so still valid): the `cal` = `clear` method. Sensor runs at `TCS34725_GAIN_60X` (`TCS_GAIN`), 154 ms, since 2026-11-29: at 1X white gave only ~30 raw counts. The firmware stores the gain with the references and erases them if `TCS_GAIN` changes. Two-point method (`cal` = `2pt`, 2026-11-29): `CAL BLACK` + `CAL WHITE` raw counts stored in flash (`Preferences` namespace `tcscal`). Changing gain or integration means recalibrating both (procedure in `README.md`).
- `CAL BLACK` / `CAL WHITE` / `CAL CLEAR` stay serial-only (refused over MQTT, public broker); only the read-only `CAL` status works over MQTT. Any calibration change clears the target.
- Every command argument is range-checked or whitelisted (public broker). MQTT commands over 64 bytes are dropped. Keep firmware limits identical to the app's `RigCommands`; change both together.
- New JSON fields must also go into the app's `ReadingParser` (with range checks), `android-app/tools/fake_rig.py`, `logger.py` and the docs.
- Changes must compile: `arduino-cli compile --fqbn esp32:esp32:esp32 lab_dip_esp32`.
- `mqtt.setBufferSize(768)`, `StaticJsonDocument<1024>`, `out[640]` stay (raised 2026-11-30 for the `dry_*` fields): smaller buffers silently drop full payloads.
- Wet-to-dry model: `lab_dip_esp32/wet_dry_model.h` (gitignored, from `allbardata.csv`) is included only if present (`__has_include`). `WET <0.5-4>` / `WET OFF`; `dry_*` fields only when `cal` = `2pt`.

### Python
- Camera changes: run `python camera/test_cam_capture.py`; texture: `python camera/test_texture.py`; QR: `python camera/test_qr.py`; wet-to-dry: `python test_wet_dry.py`.
- YOLO texture: photos are grayscale centre squares at capture AND predict (same `--frac`); a capture session goes wholly to train or val (`split`), never both. Laptop-webcam training is a stand-in: say so, and retrain on Pi camera photos. Ultralytics analytics are off on this laptop (`sync=False`); keep them off. `texture_raw/`, `texture_yolo/`, `runs/` are gitignored; the capture camera sees the room, never commit those photos unchecked.
- `opencv-python` and `opencv-python-headless` must not both be installed (they share `cv2`; the headless one removes the GUI that `texture_capture.py` needs).
- QR text is untrusted: send it only as `ID <text>` after the firmware ID rule (`[A-Za-z0-9 _.-]{1,24}`).
- `results/wet_dry_model.h` and `edge_bench_esp32/wet_dry_model.h` are derived from `allbardata.csv`: gitignored, same permission rule as the data. Never wire the model into the firmware before the TCS true-Lab calibration.
- Scripts that read downloaded or factory-supplied files: treat the files as untrusted data.
- Texture: laptop needs `torch torchvision onnx onnxruntime pillow`; the Pi needs only `onnxruntime opencv-python numpy` (no PyTorch). Rebuild the model with `python camera/texture_train.py`; enrolment and classify must use the same camera, box, light and `tile_px` (stored in `texture_enrol.npz`). `--thresh 0.80` is a guess: set it after the first real enrolment.

### Security
- Wi-Fi credentials only in the gitignored `lab_dip_esp32/secrets.h` (template `secrets.example.h`). The camera sketch holds placeholders: set real values only in a local copy. Never commit real Wi-Fi or broker credentials.
- The public broker lets anyone read data and send commands. Use a private TLS broker (planned: Mosquitto on the Pi) for real trials.
- `fake_rig.py` defaults to `rvu/team11/labdip/fake`: never point it at the real topic while the rig is running.

### Workflow
- After every completed task, add a dated entry to "Status" below (and to `android-app/progress.md` for app work).
- Update the matching doc when behaviour, wiring, calibration or a key decision changes; keep `explanation.md` and `README.md` current.
- Don't commit or push unless asked. Commits are authored by the user only: no `Co-Authored-By` or other Claude trailers.
- Remotes: `origin` (team repo) and `mine` (Pdpriya62). Push to both when asked to publish.
- Untracked personal files in the root (zips, WhatsApp media, PDFs, `ieee paper/`): never commit them unless asked.

## Status
Newest first.

### 2026-11-30
- Wet-to-dry model in the rig firmware: `WET <pressure>` / `WET OFF`, JSON `wet`, `dry_L/a/b`, `dry_deltaE` (only with `cal=2pt`); buffers raised (JSON 1024 B, out 640 B, MQTT 768 B). Measured on the ESP32: 18.38 µs per call, 604 B (`edge_bench_esp32`). White paper reads L 100.0 with `cal=2pt`. App: parses/validates `cal`, `wet`, `dry_*`; hex colour-code target in Controls (`hexToLab()`); 48 unit tests pass, lint 0 errors. `logger.py` + `fake_rig.py` carry the new fields; `start_demo.bat` logs to `demo_trials_v3.csv`. Added `pitch.md` (5 speakers, rubric-mapped, novelty, Q&A), `writeup.md` (handwritten SEE write-up), `report_updates_reference.md` (what changed after the report/PPT; report and PPT unchanged). Found: a loose DHT11 makes the ESP32 reboot (interrupt WDT in the DHT library).

### 2026-11-29
- TCS gain raised to `GAIN_60X` (white paper gave only 27-31 raw counts at 1X, so `CAL BLACK` could never pass the 200-count span check). Firmware uploaded to the rig on COM9; rig on Wi-Fi "408", MQTT online. Demo running via `start_demo.bat` (logger now writes `demo_trials_v2.csv`, the old file has the pre-`cal` header).
- Firmware: TCS two-point calibration (`CAL`, serial-only `CAL BLACK` / `CAL WHITE` / `CAL CLEAR`, stored in flash, clears the target, saturated readings not published), new JSON field `cal` (`2pt` / `clear`). Compiles (77 % flash). `fake_rig.py` sends `cal`; `logger.py` logs it and refuses to append to an older-format CSV. App not changed yet (its parser ignores unknown keys): `cal` still to add to `ReadingParser`, Room (schema v2) and CSV export. Not yet run on the rig.
- Texture YOLO trained on public TextileClass-7 (CC BY 4.0; 4 classes, re-split by garment): held-out test top-1 0.827 (wool weakest, 0.71), NCNN agrees with PyTorch 260/260. Pi handover package `dist/pi_texture.zip` + `camera/pi_texture_handover.md`. Dataset in gitignored `datasets_ext/`.
- Pi is a Raspberry Pi 4 Model B (camera version still unknown). Texture model is now Ultralytics YOLOv8n-cls exported to NCNN, trained with the laptop webcam for now: `camera/texture_capture.py`, `camera/texture_yolo.py` (split / train / export / predict). Checked end to end on synthetic patterns (NCNN 5.6 MB, ~20 ms per photo on the laptop); no real fabric trained yet. Enrolment model `camera/texture.py` kept as fallback. Installed `ultralytics`, `ncnn`, `pnnx`; removed the duplicate `opencv-python-headless`; Ultralytics `sync` set to False.

### 2026-11-28
- Started the edge AI to-do (prerequisites still unknown): `wet_dry.py` (poly3 chosen: mean CIEDE2000 error 2.13 vs 13.10 uncorrected, 35 terms, ~604 B; `test_wet_dry.py` checks the gcc-compiled C header against Python), `camera/qr.py` + `test_qr.py`, `edge_bench.py` (laptop texture 16.5 ms per photo, 159 MB peak RAM) and `edge_bench_esp32/` (compiles). Bath anomaly not started: no real bath logs and no fault labels in the synthetic set. `allbardata.csv` has 49 batches (earlier "about 92" was wrong). Installed `torchvision`, `onnx` on the laptop.
- Texture model (`edge_ai.md` item 4 revived, minimal set now 12, 4, 1, 3, 6, 9, 10, 11): classes cotton / denim / wool / polyester; no own dataset, public pre-training + 3-photo enrolment. Added `camera/texture.py`, `camera/texture_train.py`, `camera/test_texture.py` (passes, 4/4 on synthetic patterns enrolled red and tested blue); ImageNet-only `texture_model.onnx` exported (3.7 MB, gitignored with `texture_enrol.npz`). Edge AI to-do in `edge_ai.md` section 7.
- Received `allbardata.csv` (real wet/dry colour data from a paper author); gitignored. New `edge_ai.md` item 12 wet-to-dry model (first check: Random Forest mean CIE76 error 3.85, batch-grouped CV), section 3 colour-code / Pantone targets (converted to `TARGET L a b` in the app, no firmware change), section 6 dataset notes; minimal set 12, 1, 3, 6, 9, 10, 11 (texture item 4 added later the same day). README, `explanation.md`, `dye_buying_guide.md` (log wet and dry Lab) updated; last pH mention removed from `data_collection_plan.md`.
- pH sensor dropped: no PH-4502C, no `ph` field in firmware, app, `logger.py` or `analyze.py`. The pH notes in the 2026-11-22 entry below no longer apply.
- Demo dye is now Kadam Pakka Rang (household hot-water dye, 10-shade combo) with DyFix fixer on white 100 % cotton: 70-80 °C, salt, 25-30 min, DyFix rinse. Small-swatch recipe from sachet stock solutions (teaspoon doses), `BATH 75`, `CONC` = teaspoons of stock per 250 mL. Rewrote `dye_buying_guide.md`.
- `edge_ai.md`: pH removed; Pi camera notes added (version check command, field of view and focus per version at 8 cm, swatch sizes, LED light needed because the Pi camera has no flash, ribbon cable rated 80 °C, QR label must be masked out); items 1, 4, 6, 7, 8 updated.

### 2026-11-22 (upscale plan, no code yet)
- Decided: QR code per sample (decoded by the Pi from the photo, sends `ID <code>` to the rig); Raspberry Pi + Pi camera module replaces the ESP32-CAM; PH-4502C pH module + BNC probe on the existing ESP32. ESP32 stays the sensor node; Pi and ESP32 talk only through MQTT.
- pH wiring: `V+` to 5V, `G` to GND, `Po` through 10k to GPIO 34, 15k from GPIO 34 to GND (5 V becomes 3.0 V; never connect `Po` directly). ADC1 pin only (ADC2 fails with Wi-Fi on). Two-point calibration in pH 4.00 and 6.86/7.00 buffers; DS18B20 temperature compensation. Probe rated to about 60 °C.
- Demo dye: cold-brand reactive dyes (red, yellow, blue) on cotton at 30-40 °C with salt and soda ash (pH about 10.5-11). Details in `dye_buying_guide.md`.
- Added `edge_ai.md` (edge AI roadmap: TinyML on ESP32, vision models on the Pi, offline Mosquitto, edge metrics, public datasets), `data_collection_plan.md` (real lab-dip data from Bengaluru units; the rig is never left at a site), `dye_buying_guide.md`.

### 2026-11-14
- `images/` keeps only the white reference photos; new demo logs added.

### 2026-11-13
- Demo run: camera captures and trial logs (`camera_log.csv`, `demo_trials.csv`); demo launcher `start_demo.bat`, demo steps, pitch script and A3 poster. Hands-free camera mode (`--every N`). App: pause/resume buttons and one-tap sample update; firmware `PAUSE` / `RESUME`.

### 2026-11-12
- Calibration against white paper: TCS34725 `GAIN_1X`, gains `1.0 / 1.585 / 2.708`; ESP32-CAM locked white balance and exposure (`MANUAL_EXPOSURE 150`) with `--flat` white reference.

## Next
- [ ] Weigh one Kadam sachet; buy measuring spoons or a syringe, steel bowl, white cotton (see `dye_buying_guide.md`)
- [ ] Tell Claude the Pi camera version (`rpicam-hello --list-cameras`; Pi is a Pi 4 Model B; decides the `picamera2` setup and box height)
- [ ] Camera box: constant white LED light for the Pi camera (no flash), new `--flat` white reference
- [ ] Pi: port `cam_capture.py` from HTTP fetch to `picamera2`; add `cv2.QRCodeDetector` that sends `ID <code>`; mask the QR label out of colour and levelness
- [ ] Mosquitto on the Pi with auth + TLS; move rig, app and scripts to it
- [ ] Dye batches per `dye_buying_guide.md` section 5 for a real labelled dataset
- [ ] Factory visits per `data_collection_plan.md`
- [ ] Upload the firmware, run `CAL BLACK` (matte black) and `CAL WHITE` (white paper), check white reads L ≈ 100 and a grey card about L 50; log to a new CSV
- [ ] App: `cal` field in `ReadingParser` (whitelist `2pt` / `clear`), Room schema v2 migration, CSV export, show it on Live
- [ ] Upload `edge_bench_esp32` to the ESP32, record wet-to-dry latency; run `edge_bench.py` on the Pi
- [ ] Colour-code / Pantone target (`edge_ai.md` section 3); decide app only or also scripts
- [ ] Check the paper for the pressure unit, fabric/dye and the `d` batch prefix; ask the author before publishing the data
- [ ] Texture YOLO: send `dist/pi_texture.zip` to the camera person; on the Pi 4 measure ms per photo and accuracy on our 4 swatches; retrain on Pi camera photos; add `texture` to the `.../cam` payload and the app
- [ ] Edge AI minimal set (`edge_ai.md` items 12, 4, 1, 3, 6, 9, 10, 11); with measured latency, size, RAM, accuracy; full checklist in `edge_ai.md` section 7
- [ ] Carried over from the app: end-to-end test with the real rig, bath alert timing, 30 min soak test, release key
