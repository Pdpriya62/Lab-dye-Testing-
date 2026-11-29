# Fabric texture model: Raspberry Pi 4 handover

What you get, how to run it on the Pi with the camera, and how to improve it with your own photos.

## What the model does
Looks at a photo of fabric and says `cotton`, `denim`, `wool` or `polyester` (or `unknown` when it is not sure). It uses the texture only: photos are turned to grayscale first, so the dye colour does not matter.

- Model: Ultralytics YOLOv8n-cls (image classification), exported to NCNN for the Pi 4 CPU.
- Trained on the public **TextileClass-7** dataset (Mendeley Data, [doi page](https://data.mendeley.com/datasets/m2h53zr39s), CC BY 4.0: credit it in any report). Only its Cotton, Denim, Polyester and Wool images were used. Photos of one garment taken in a burst were kept together in one split, so the test accuracy is from garments the model never saw.
- Test accuracy on held-out public photos: see `MODEL_INFO.txt` in the package. Those photos come from phones, not from our camera box: expect lower accuracy on the Pi camera until the model is retrained on Pi photos (section 4).

## Package contents
```
LabDip_Pi4_Fabric_Texture_Model_<date>/
  best_ncnn_model/        the model (model.ncnn.param, model.ncnn.bin, metadata.yaml)
  best.pt                 the same model in PyTorch format, needed only for retraining
  texture_yolo.py         predict / capture split / retrain / export
  texture_capture.py      saves training photos from the Pi camera
  MODEL_INFO.txt          classes, training data, accuracy, date
  pi_texture_handover.md  this file
```

## 1. Set up the Pi 4 (once)
Use **Raspberry Pi OS 64-bit** (Bookworm or newer). The 32-bit OS cannot install Ultralytics.
```
sudo apt update && sudo apt install -y python3-picamera2 python3-opencv
python3 -m venv --system-site-packages ~/tex        # system packages = picamera2 and OpenCV from apt
source ~/tex/bin/activate
pip install ultralytics ncnn
yolo settings sync=False                            # no usage analytics
rpicam-hello --list-cameras                         # note the camera: ov5647 = v1, imx219 = v2, imx708 = v3
```
Do not `pip install opencv-python` on top: the apt OpenCV is enough, and two OpenCV packages break each other.

## 2. Run it
```
cd LabDip_Pi4_Fabric_Texture_Model_2026-11-29      # the unzipped folder
python texture_yolo.py predict --model best_ncnn_model --picamera      # live, q quits (needs a desktop)
rpicam-still -n -o test.jpg && python texture_yolo.py predict --model best_ncnn_model --file test.jpg
```
Output per photo: `test.jpg: denim  (conf 0.87, 120 ms)`. Below `--thresh 0.6` it says `unknown`.

- The fabric must fill the centre square (80 % of the short side, `--frac 0.8`) and be **in focus**: texture needs sharp threads. Camera v1 is fixed focus and blurry closer than about 1 m; v2 can be refocused by turning the lens; v3 has autofocus (closest ~10 cm; v3 wide ~5 cm).
- Light: constant white LED, no flash. Same light every time.
- Write down the ms per photo: that is the edge latency number for the report.

## 3. Things you may change
| What | Where | Default |
|---|---|---|
| Confidence for `unknown` | `--thresh` | 0.6 |
| Centre square size | `--frac` (use the same value for capture and predict) | 0.8 |
| Camera resolution / settings | `frames()` in `texture_yolo.py`, the `picamera2` configuration | full-resolution still |
| Classes | `CLASSES` in `texture_yolo.py` (retrain after a change) | cotton, denim, wool, polyester |

Lock exposure and white balance for repeatable photos, e.g. after `cam.start()`:
`cam.set_controls({"AeEnable": False, "AwbEnable": False, "ExposureTime": 10000, "AnalogueGain": 1.0})`.

## 4. Make it better with Pi camera photos (recommended)
The public photos look different from our box (scale, light, sensor). Retraining with Pi photos fixes most of that.

1. Capture two sessions per fabric. Between them change the area of the cloth, the angle and the light a little:
   ```
   python texture_capture.py --fabric cotton --piece s1 --picamera     # A = auto-save, Q = quit, ~200 photos
   python texture_capture.py --fabric cotton --piece s2 --picamera
   ```
   Repeat for denim, wool, polyester. Photos go to `texture_raw/<fabric>/<session>/`. Keep the sharpness number green.
2. Split (s1 trains, s2 validates; never the same session in both):
   ```
   python texture_yolo.py split
   ```
3. Retrain. On the laptop is much faster: copy `texture_raw/` back to the team. On the Pi it works but is slow (hours):
   ```
   python texture_yolo.py train --epochs 30
   python texture_yolo.py export --model runs/texture/train/weights/best.pt
   ```
   `train` downloads `yolov8n-cls.pt` (ImageNet start) once. To start from this model instead, change `YOLO("yolov8n-cls.pt")` in `train()` to `YOLO("best.pt")`.
4. Copy the new `runs/texture/train/weights/best_ncnn_model/` over the old one.

## 5. Honest reporting
- Public test accuracy and accuracy on our 4 demo swatches are different numbers: report both, and say which camera.
- One swatch per fabric means session s2 is the same cloth as s1: that validation is optimistic.
- The capture camera can see the room: check photos before sharing them.
