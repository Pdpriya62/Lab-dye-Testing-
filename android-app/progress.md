# Progress

Update after every completed prompt or task. Newest first.

## 2026-11-30
- Controls: target from a **hex colour code** (`#1F4E79`): `hexToLab()` in `ColorMath.kt` (sRGB, D65, same maths as the firmware), fills L, a, b and sends `TARGET`. Pantone stays future work (licensed values).
- `ReadingParser` / `Reading`: new optional fields `cal` (whitelist `2pt` / `clear`), `wet`, `dry_L`, `dry_a`, `dry_b`, `dry_deltaE` (range-checked), from the firmware's wet-to-dry mode. Parsed and validated; not stored in Room yet.
- `testDebugUnitTest` 48 pass (new: wet-to-dry fields, hex conversion), `lintDebug` 0 errors, `assembleDebug` ok.

## 2026-11-29
- Firmware sends a new field `cal` (`2pt` = two-point black/white TCS calibration, `clear` = old clear-channel method). `tools/fake_rig.py` now sends `"cal": "2pt"`. The app ignores it for now (`ignoreUnknownKeys`), so nothing breaks.
- Next for the app: `cal` in `ReadingParser` (whitelist `2pt` / `clear`, unit test), Room schema version 2 migration, CSV export column, show it on Live. Readings with different `cal` values must not be compared.

## 2026-11-28 (plan change, no code yet)
- pH sensor dropped: the `ph` work planned on 2026-11-22 (`ReadingParser`, Live gauge, Trend chart, CSV column, Room schema version 2, `tools/fake_rig.py`) is cancelled. No app change needed.

## 2026-11-22 (upscale plan, no code yet)
- Decided the upscale: QR code per sample (decoded by the Pi, sends `ID <code>` to the rig), Raspberry Pi + Pi camera replacing the ESP32-CAM, PH-4502C pH module + BNC probe on the existing ESP32 (`Po` through a 10k/15k divider to GPIO 34). The ESP32 stays the sensor node; Pi and ESP32 talk only through MQTT.
- Added planning docs in the repo root: `../edge_ai.md` (edge AI roadmap, hardware, pH notes, public datasets), `../data_collection_plan.md` (real lab-dip data from Bengaluru units; the rig is never left at a site), `../dye_buying_guide.md` (cold-brand reactive dyes, offline/online shops, recipe, dataset plan).
- App impact when pH lands: `ph` (0-14) in `ReadingParser`, Live gauge, Trend chart, CSV column, Room schema version 2 migration, `tools/fake_rig.py`. Keep limits identical to the firmware `runCommand()`.
- Open: Pi model and camera version (decides the `picamera2` setup).

## 2026-11-12 (audit: intro ANR)
- Root cause of the intro ANR: `Backdrop` rebuilt the full-screen weave `Path` (~1500 points, a `sin()` each) on every frame, on every screen. Experiment with the weave off: slow UI-thread frames 44 to 0. Fix in `ui/theme/Theme.kt`: paths built once per size with `drawWithCache`, animated by `translate()` only (same wave, same direction).
- Measured on the intro (emulator, host GPU, 12 s): slow UI-thread frames 44/20/21 before, 0/12/6/7/4 after; median frame 38 ms before, 28–34 ms after. 46 unit tests pass, lint 0 errors.
- Open, not fixed: Live has ~1 slow frame per second (2.6% jank), matching the 1 s ticker that rebuilds the whole `LiveUiState`. Minor; candidate fix is to tick only the age text.

## 2026-11-12 (camera card in the app)
- Built `app-change.md`: `camTopic()`, `CamResult` + `CamParser` (untrusted input rules), `CameraRepository` (in memory, see architecture.md), `MqttRepository` subscribes `.../cam` and routes it away from `ReadingParser`, `LiveUiState.cam`, `CameraCard` + `LevelnessGrid` on Live (also shown before the first rig reading), `SplitSwatch` takes a ΔE label.
- `testDebugUnitTest` 46 pass (11 new `CamParserTest`), `lintDebug` 0 errors, `assembleDebug` ok.
- Emulator (Medium_Phone, host GPU): onboarding, Connect, Live; a real `cam_capture.py --mqtt` result showed with ΔE2000 0.27 Pass and the 3×3 grid matching the script (max 2.57, mean 1.18, Uneven); 4×4 without target showed "No target set"; 4 malformed `.../cam` payloads did not crash the app. On a 2 GB software-GPU emulator the intro animation caused an ANR before any changed code ran; with 4 GB and host GPU it was smooth. Not yet run on the phone.
- Firmware: fixed NTP never starting when Wi-Fi connected during `setup()` (cause of the 1970 timestamps). Flashed both boards; main and camera ran together on the `408` hotspot with no brownouts.

## 2026-11-12 (camera station)
- Firmware: TCS34725 reading is the per-channel median of 3 reads (steadier ΔE). JSON unchanged. Compiles: 76% flash. Not flashed yet.
- `camera/cam_capture.py` rebuilt on OpenCV: automatic patch detection (centre fallback), glare mask, `--flat` white-paper flat-field, ΔE2000 vs target, levelness grid with annotated photo, `--mqtt` (sample/target/sensor Lab from the rig, result on `rvu/team11/labdip/cam`), `--loop` for the demo. `camera/test_cam_capture.py`: 14/14 pass. MQTT round trip verified on a test topic (592 B payload).
- Wrote `app-change.md`: plan for the camera card on Live (contract, parser, in-memory repository, levelness grid). App code not changed yet.

## 2026-11-01 (docs and release)
- Wrote `explanation.md`: end-to-end walkthrough, colour maths, rig presence, key files, decisions, testing, limits.
- Updated `CLAUDE.md`: topics and command rules, rig presence, IPv4, new UI packages, firmware secrets, signing, fake rig topic, firmware compile check, user-only commits, both remotes.
- Committed on `android-app-v1`, merged into `main` (with the teammates' `camera/` commits from `origin/main`), pushed to both remotes.

## 2026-11-01 (checklist pass)
- Wi-Fi credentials moved out of `lab_dip_esp32.ino` into `lab_dip_esp32/secrets.h`, gitignored through a new root `.gitignore`; template `secrets.example.h`. Firmware compiles.
- Release signing: `app/build.gradle.kts` reads `keystore.properties` (gitignored, with `*.jks` and `*.keystore`); without it the release stays unsigned. Steps in `readme.md`. No key was created.
- Release APK with R8: 2.3 MB (limit 15 MB). A debug-signed copy installed and launched without crashing; the screens could not be checked because the phone locked. Debug build reinstalled afterwards.

## 2026-11-01 (rig presence)
- App now says "Rig offline" (red) when the ESP32 isn't there, separate from "Broker offline". Firmware connects with an MQTT last will (retained `offline` on `rvu/team11/labdip/status`), publishes retained `online` on connect, keep-alive 10 s, so the broker flags an unplugged rig in about 15 s. Until the reflash, the app treats no reading for 10 s as offline. Logic in `rigLink()` with `RigLinkTest`.
- Live: red "Rig offline" pill with "Showing the last reading from N min ago"; amber "No new data" only when the rig says online but sends nothing (e.g. colour sensor missing). Rig controls warns when the rig is offline.
- 35 unit tests pass, lint 0 errors, firmware compiles (76% flash). Seen on the phone with the ESP32 unplugged.

## 2026-11-01 (rig commands)
- Readings with the ESP32 unplugged came from two `tools/fake_rig.py` processes publishing on the real topic. Stopped them; `fake_rig.py` now defaults to `rvu/team11/labdip/fake`.
- Firmware: commands now work over MQTT on the same broker. It subscribes to `rvu/team11/labdip/cmd` and replies on `.../ack`. Serial and MQTT share `runCommand()` with range and whitelist checks; app commands also print on serial. It publishes only when the colour sensor returns light, and omits ambient, humidity and lux when those sensors fail. OLED shows "No colour sensor". Compiles: 76% flash. Not flashed yet.
- App: Rig controls screen (tune button on Live) for capture, target Lab, sample ID, fabric, dye, concentration and bath setpoint, with a reply log and a 5 s "no reply" warning. `RigCommands` validates input; `MqttRepository.send()` publishes, `replies` carries checked rig replies. Topic field rejects `+` and `#`.
- Live: the pill turns amber with "No new data · N min ago" when the rig stops sending for more than 10 s.
- Checked on the phone with a stand-in responder on the broker: commands arrive and replies show. Not yet tested against the reflashed ESP32.
- `testDebugUnitTest` 30 tests pass (new `RigCommandsTest`); `lintDebug` 0 errors.

## 2026-11-01 (rig online)
- Real rig verified: ESP32 on COM9 runs `lab_dip_esp32.ino`, prints JSON every 3 s with NTP time, and publishes to `broker.hivemq.com` / `rvu/team11/labdip/data`.
- Fixed "Offline" in the app: the client resolved `broker.hivemq.com` to its IPv6 address, which refused port 1883 (`Connection refused: broker.hivemq.com/[2a01:578:13::348:a03d]:1883`). `MqttRepository.connect` is now `suspend`, resolves on `Dispatchers.IO` and prefers IPv4, keeping the host name for TLS checks.
- Fixed Samples cards: the red swipe-to-delete layer showed through the translucent glass; it now draws only while swiping.
- Seen on the phone: Live, Trend and Samples fill with S001 from the rig. ΔE is 24.85 (fail) because no target is set yet (`target_set:false`).

## 2026-11-01
- Re-skinned the app to the violet glass mock-up (`original-45e9928e108b001110bff9260d116afe.webp`): new palette in `ui/theme/Color.kt` (`Night`, `Dusk`, `Violet`, `Orchid`, `Indigo`, `GlassViolet`, `NavSurface`); cards and buttons now fade from clear glass to violet.
- `Backdrop` is now animated: top-right spotlight, slow-drifting dye blobs and a faint rippling woven-thread texture. It redraws in the draw phase only, so screens do not recompose.
- Onboarding rebuilt as 5 feature slides (colour match, bath alerts, room conditions, trends, sample records): pulsing orb with a spinning dye ring, parallax swipe, animated page dots, glow colour follows the slide.
- The feature intro now plays on every app launch. First run continues to Connect; later runs go straight to Live.
- `testDebugUnitTest` (26 tests) and `lintDebug` pass: 0 errors, 25 warnings.

## 2026-10-30
- Removed Android Studio "new project" template leftovers: `com.example.myapplication` sources and tests, `backup_rules.xml`, `Theme.MyApplication` (light theme had overridden `Theme.LabDip` on `MainActivity`) and a duplicate `include(":app")`.
- Build note: default `JAVA_HOME` is Zulu JDK 11; run Gradle with Android Studio's `jbr` (JDK 17+).

## 2026-10-29 (build)
- Built the app in this folder: `com.team11.labdip`, minSdk 26, full stack in `libs.versions.toml`, R8 + resource shrinking on release.
- Data: `ReadingParser` (size cap, strict decode, range checks, text whitelist), Room (`readings`, schema exported to `app/schemas/`), `ReadingRepository` (10 msg/s cap, drop counter), `MqttRepository` (HiveMQ, MQTT 3.1.1, auto-reconnect 1–30 s, TLS required in release), `SettingsRepository` (DataStore + Tink/Keystore-encrypted password).
- UI in the mock-up style: Onboarding (3 pages), Connect, Live (metric gauge, split swatch, reading cards, bath alert banner + one vibration), Trend (5 interactive charts), Samples (swipe delete + undo), Sample detail (charts, CSV export via share sheet), Settings (validation, test connection).
- Firmware (`lab_dip_esp32.ino`): `mqtt.setBufferSize(512)` (the 256 B default silently dropped full payloads); publishes `target_L/a/b` + `target_set`; `TARGET` checks it parsed 3 numbers.
- `tools/fake_rig.py`: publishes firmware-shaped JSON with bath excursions, sensor dropouts and ~5% malformed messages.
- Tests: 27 JVM unit tests (parser, status, CSV, colour maths, settings validation, repository with Turbine) and 3 in-memory Room DAO tests on the Samsung A26 (SM-A266B, Android 16). All pass. `lintDebug`: 0 errors.

## 2026-10-29
- Added `CLAUDE.md`: stack, architecture, UI, security, testing and workflow rules for every Claude session.
- Created `LabDipMonitorApp/` with planning docs: `prd.md`, `app-flow.md`, `frontend.md`, `architecture.md`, `database.md`, `security.md`, `readme.md`, `explanation.md` (stub), `progress.md`.
- Hardware check: ESP32 detected on `COM9` (CP210x), but it runs ESP-AT firmware, not `lab_dip_esp32.ino`. Sensors not verified yet.

## Next
Done so far:
- [x] Android project `com.team11.labdip`: minSdk 26, targetSdk 36, version catalog
- [x] Theme tokens, dark only (violet glass since 2026-11-01)
- [x] `ReadingParser`: size cap, strict decode, range checks, string whitelist
- [x] `MqttRepository`: HiveMQ, auto-reconnect 1–30 s, TLS required in release (F1, F9)
- [x] Room `readings` table with exported schema; `ReadingRepository` caps at 10 msg/s and counts drops (F7, F10)
- [x] `SettingsRepository`: DataStore, password encrypted with Tink/Keystore
- [x] Screens: Onboarding, Connect, Live, Trend, Samples, Sample detail, Settings (F2–F6)
- [x] CSV export through the share sheet (F8)
- [x] Release hardening: R8 and resource shrink on, cleartext off, `allowBackup="false"`, data extraction rules
- [x] Firmware: `setBufferSize(512)`, publishes `target_L/a/b` and `target_set`
- [x] `tools/fake_rig.py` test publisher
- [x] JVM unit tests and in-memory Room DAO tests; lint 0 errors
- [x] Template leftovers removed
- [x] UI re-skin to the violet mock-up, animated textile backdrop, 5-slide feature intro on every launch

To do:
- [x] Move the Wi-Fi SSID and password into gitignored `lab_dip_esp32/secrets.h`
- [x] Flash `lab_dip_esp32.ino` to the ESP32 on COM9
- [x] Confirm sensors and JSON on serial at 115200
- [ ] Reflash `lab_dip_esp32.ino` with MQTT commands, then send each command from Rig controls and check the reply
- [ ] Set a target (`TARGET` or `CAPTURE`, now possible from the app) so ΔE is measured against a real shade
- [ ] Private broker with auth before real trials (public broker lets anyone send commands)
- [ ] End-to-end test with the real rig: app values match `Serial.println(out)` value for value
- [ ] Bath alert appears within 1 reading of the firmware raising it
- [ ] Soak test: Live screen 30 min with no crash and no memory growth
- [ ] Verify the F5 lux out-of-range warning on a device
- [x] Release signing: `signingConfig` from gitignored `keystore.properties`
- [ ] Create the release key (`keytool`, see `readme.md`) and keep a backup
- [x] Release APK under 15 MB (2.3 MB)
- [ ] Check every screen on the R8 release build (TLS on), then Play internal track with automatic protection
- [ ] Decide open PRD questions: ΔE threshold per customer (CIE76 or CIEDE2000); private broker instead of `broker.hivemq.com`
- [x] Write `explanation.md` (keep it current from now on)
- [x] Commit and merge `android-app-v1`; push to `origin` and `mine`
