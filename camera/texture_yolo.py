"""
Fabric texture classifier with Ultralytics YOLOv8n-cls, exported to NCNN for the Raspberry Pi 4 (edge_ai.md item 4).
Classes: cotton, denim, wool, polyester. Photos are grayscale centre squares, so dye colour cannot decide.

  pip install ultralytics ncnn            # laptop; on the Pi 4 (64-bit OS): pip install ultralytics ncnn
  0. public:   python camera/texture_yolo.py import --src datasets_ext/textileclass7/extracted   (TextileClass-7, CC BY 4.0)
               then train / export as below; or use your own photos:
  1. capture:  python camera/texture_capture.py --fabric cotton --piece s1      (each fabric, sessions s1 and s2)
  2. split:    python camera/texture_yolo.py split                               texture_raw/ -> texture_yolo/train|val
  3. train:    python camera/texture_yolo.py train --epochs 30                   -> runs/texture/train*/weights/best.pt
  4. export:   python camera/texture_yolo.py export --model runs/texture/train/weights/best.pt   -> best_ncnn_model/
  5. predict:  python camera/texture_yolo.py predict --model best_ncnn_model --camera 0     (or --file x.jpg, --picamera)

Split rule: a whole capture session ("piece") goes to train OR val, never both. With one physical swatch per
fabric, capture two sessions (different area, angle, light): s1 trains, s2 validates. Laptop-webcam training is a
stand-in: retrain with Pi camera photos once the camera is known (same commands, --picamera in capture).
"""
import argparse, os, re, shutil, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE) if os.path.basename(HERE) == "camera" else HERE   # repo root, or the Pi package folder
CLASSES = ("cotton", "denim", "wool", "polyester")
PIECE_RE = re.compile(r"[A-Za-z0-9_-]{1,24}")
MARKER = ".made_by_texture_yolo"                   # split only ever deletes a folder it made itself
SAVE_PX = 320                                      # stored size; training crops/resizes to --imgsz


def prep(frame, frac=0.8, size=SAVE_PX):
    """Grayscale centre square (frac of the short side), resized to size x size, 3 channels (BGR)."""
    import cv2
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    h, w = g.shape; s = int(min(h, w) * frac); y, x = (h - s) // 2, (w - s) // 2
    g = cv2.resize(g[y:y + s, x:x + s], (size, size), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)


def sharpness(img):
    import cv2
    return float(cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())


def split(raw, out, val_pieces=None):
    """raw/<class>/<piece>/*.jpg -> out/{train,val}/<class>/. Val = the named pieces, else each class's last piece."""
    if os.path.isdir(out):
        if not os.path.exists(os.path.join(out, MARKER)): raise SystemExit(f"{out} exists and was not made by split: not touching it")
        shutil.rmtree(out)
    counts = {}
    for c in CLASSES:
        cdir = os.path.join(raw, c)
        pieces = sorted(p for p in os.listdir(cdir) if os.path.isdir(os.path.join(cdir, p))) if os.path.isdir(cdir) else []
        if not pieces: continue
        if len(pieces) < 2: raise SystemExit(f"{c}: only session {pieces[0]!r}. Capture a second session (e.g. --piece s2) for validation.")
        val = [p for p in pieces if p in (val_pieces or [])] or pieces[-1:]
        for p in pieces:
            part = "val" if p in val else "train"
            dst = os.path.join(out, part, c); os.makedirs(dst, exist_ok=True)
            for f in os.listdir(os.path.join(cdir, p)):
                if f.lower().endswith((".jpg", ".png")):
                    shutil.copy2(os.path.join(cdir, p, f), os.path.join(dst, f"{p}_{f}"))
                    counts[(c, part)] = counts.get((c, part), 0) + 1
    if not counts: raise SystemExit(f"no photos in {raw}/<class>/<piece>/")
    open(os.path.join(out, MARKER), "w").close()
    for c in CLASSES:
        if (c, "train") in counts: print(f"{c:10s} train {counts[(c, 'train')]:4d}   val {counts.get((c, 'val'), 0):4d}")
    return counts


SRC_RE = re.compile(r"^(.*?)(\d+)_(?:jpe?g|png)\.rf\.[0-9a-f]+\.jpg$", re.I)   # Roboflow: <photo>_jpg.rf.<hash>.jpg


def import_public(src, out, seed=0, train_frac=0.70, val_frac=0.15):
    """Public Roboflow-style export (<split>/<Class>/*.jpg, e.g. TextileClass-7) -> out/{train,val,test}/<class>/.
    The download's own split puts burst photos of one garment (consecutive numbers) in train AND test, so all its
    splits are pooled and re-split by piece: photos whose numbers are within 2 of each other are one piece.
    Train keeps Roboflow's augmented copies; val and test keep one copy per photo. Images are untrusted:
    unreadable files are skipped. Output is grayscale, same as capture."""
    import cv2, random
    if os.path.isdir(out):
        if not os.path.exists(os.path.join(out, MARKER)): raise SystemExit(f"{out} exists and was not made by this script: not touching it")
        shutil.rmtree(out)
    rng, counts = random.Random(seed), {}
    for c in CLASSES:
        files = []                                   # (prefix, number, path)
        for sp in sorted(os.listdir(src)):
            for d in (os.listdir(os.path.join(src, sp)) if os.path.isdir(os.path.join(src, sp)) else []):
                if d.strip().lower() != c or not os.path.isdir(os.path.join(src, sp, d)): continue
                for f in os.listdir(os.path.join(src, sp, d)):
                    m = SRC_RE.match(f)
                    files.append((m.group(1), int(m.group(2))) + (os.path.join(src, sp, d, f),) if m else (f, -1, os.path.join(src, sp, d, f)))
        if not files: continue
        files.sort()
        pieces, prev = [], None
        for p, n, path in files:
            if prev is None or p != prev[0] or n < 0 or n - prev[1] > 2: pieces.append([])
            pieces[-1].append((p, n, path)); prev = (p, n)
        rng.shuffle(pieces)
        total, done = len(files), 0
        for piece in pieces:
            part = "train" if done < train_frac * total else "val" if done < (train_frac + val_frac) * total else "test"
            done += len(piece)
            seen = set()
            for p, n, path in piece:
                if part != "train" and (p, n) in seen: continue      # one copy per photo outside train
                img = cv2.imread(path, cv2.IMREAD_COLOR)
                if img is None: continue
                seen.add((p, n))
                dst = os.path.join(out, part, c); os.makedirs(dst, exist_ok=True)
                cv2.imwrite(os.path.join(dst, os.path.basename(path)), prep(img, frac=1.0, size=224), [cv2.IMWRITE_JPEG_QUALITY, 95])
                counts[(c, part)] = counts.get((c, part), 0) + 1
        print(f"{c:10s} pieces {len(pieces):4d}   train {counts.get((c, 'train'), 0):4d}   val {counts.get((c, 'val'), 0):4d}   test {counts.get((c, 'test'), 0):4d}")
    if not counts: raise SystemExit(f"no {', '.join(CLASSES)} folders found in {src}/<split>/")
    open(os.path.join(out, MARKER), "w").close()
    return counts


def train(data, epochs, imgsz, project):
    from ultralytics import YOLO
    m = YOLO("yolov8n-cls.pt")                     # ImageNet pre-trained, downloaded once by Ultralytics
    # Photos are already grayscale: colour jitter off. Flips are fine for fabric; erasing/scale vary the view.
    r = m.train(data=data, epochs=epochs, imgsz=imgsz, batch=32, workers=0, project=os.path.abspath(project),   # relative = moved under ~/runs
                name="train",
                hsv_h=0.0, hsv_s=0.0, hsv_v=0.3, fliplr=0.5, flipud=0.5, scale=0.5, erasing=0.2, patience=10,
                seed=0, deterministic=True, plots=True)
    best = os.path.join(str(r.save_dir), "weights", "best.pt")
    print(f"best weights: {best}")
    if os.path.isdir(os.path.join(data, "test")):  # held-out pieces never used for training or model choice
        t = YOLO(best).val(data=data, split="test", imgsz=imgsz, batch=32, workers=0, plots=False,
                           project=os.path.abspath(project), name="test")
        print(f"TEST top-1 accuracy {t.top1:.3f} (held-out pieces)")


def export(model, imgsz):
    from ultralytics import YOLO
    path = YOLO(model).export(format="ncnn", imgsz=imgsz)
    print(f"NCNN model: {path}  (copy this folder to the Pi)")


def frames(a):
    """Yield (name, BGR frame) from --file, --camera or --picamera."""
    import cv2
    if a.file:
        for p in a.file:
            img = cv2.imread(p, cv2.IMREAD_COLOR)
            if img is None: print(f"cannot read {p}"); continue
            yield os.path.basename(p), img
        return
    if a.picamera:
        from picamera2 import Picamera2                # Pi only
        cam = Picamera2(); cam.configure(cam.create_still_configuration(main={"format": "RGB888"})); cam.start()
        try:
            while True: yield "picamera", cam.capture_array()   # RGB888 in picamera2 is BGR order for OpenCV
        finally: cam.stop()
    cap = cv2.VideoCapture(a.camera)
    if not cap.isOpened(): raise SystemExit(f"camera {a.camera} not found")
    try:
        while True:
            ok, f = cap.read()
            if not ok: break
            yield f"camera {a.camera}", f
    finally: cap.release()


def predict(a):
    import cv2
    from ultralytics import YOLO
    m = YOLO(a.model, task="classify")
    live = not a.file
    for name, f in frames(a):
        x = prep(f, a.frac)
        r = m.predict(x, imgsz=a.imgsz, verbose=False)[0]
        k, conf = int(r.probs.top1), float(r.probs.top1conf)
        label = r.names[k] if conf >= a.thresh else "unknown"
        ms = sum(r.speed.values())
        if not live: print(f"{name}: {label}  (conf {conf:.2f}, {ms:.0f} ms)"); continue
        view = f.copy(); h, w = view.shape[:2]; s = int(min(h, w) * a.frac)
        cv2.rectangle(view, ((w - s) // 2, (h - s) // 2), ((w + s) // 2, (h + s) // 2), (0, 255, 0), 2)
        cv2.putText(view, f"{label} {conf:.2f}  {ms:.0f} ms", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        cv2.imshow("texture (q quits)", view)
        if cv2.waitKey(1) & 0xFF == ord("q"): break
    if live: cv2.destroyAllWindows()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["import", "split", "train", "export", "predict"])
    ap.add_argument("--src", help="import: public dataset folder (<split>/<Class>/*.jpg)")
    ap.add_argument("--raw", default=os.path.join(ROOT, "texture_raw"))
    ap.add_argument("--data", default=os.path.join(ROOT, "texture_yolo"))
    ap.add_argument("--val-pieces", nargs="*", help="split: sessions used for validation (default: last per fabric)")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--imgsz", type=int, default=224)
    ap.add_argument("--project", default=os.path.join(ROOT, "runs", "texture"))
    ap.add_argument("--model", help="export: best.pt; predict: best.pt or the best_ncnn_model folder")
    ap.add_argument("--file", nargs="+"); ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--picamera", action="store_true")
    ap.add_argument("--frac", type=float, default=0.8, help="centre square size, same as at capture")
    ap.add_argument("--thresh", type=float, default=0.6, help="min confidence, else 'unknown'")
    a = ap.parse_args(argv)
    if a.action == "import":
        if not a.src: ap.error("--src is required")
        import_public(a.src, a.data)
    elif a.action == "split": split(a.raw, a.data, a.val_pieces)
    elif a.action == "train": train(a.data, a.epochs, a.imgsz, a.project)
    else:
        if not a.model: ap.error("--model is required")
        export(a.model, a.imgsz) if a.action == "export" else predict(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
