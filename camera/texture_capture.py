"""
Capture fabric photos for the YOLOv8n-cls texture model (camera/texture_yolo.py).
Hold the fabric close and flat in front of the camera, filling the green square.

  python camera/texture_capture.py --fabric cotton --piece s1          # laptop webcam 0
  python camera/texture_capture.py --fabric cotton --piece s1 --picamera   # Pi camera (later)
Keys: SPACE save one photo, A auto-save on/off (every --every s; blurry frames skipped), Q quit.

Saved as texture_raw/<fabric>/<piece>/<n>.jpg: grayscale centre square, 320 x 320.
Per fabric: session s1 (train) and s2 (validation), each ~150-300 photos; move the fabric, tilt it, change
the area, and use different light in s2. The camera sees the room: point it only at the fabric.
"""
import argparse, os, sys, time
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texture_yolo as ty


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fabric", required=True, choices=ty.CLASSES)
    ap.add_argument("--piece", required=True, help="capture session / swatch id, e.g. s1 (letters, digits, _ -)")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--picamera", action="store_true")
    ap.add_argument("--raw", default=os.path.join(ty.ROOT, "texture_raw"))
    ap.add_argument("--frac", type=float, default=0.8)
    ap.add_argument("--every", type=float, default=0.4, help="auto-save interval, seconds")
    ap.add_argument("--min-sharp", type=float, default=60.0, help="auto mode skips frames blurrier than this")
    a = ap.parse_args(argv)
    if not ty.PIECE_RE.fullmatch(a.piece): ap.error("--piece: 1-24 letters, digits, _ -")
    a.file = None
    out = os.path.join(a.raw, a.fabric, a.piece); os.makedirs(out, exist_ok=True)
    n = len([f for f in os.listdir(out) if f.endswith(".jpg")])
    auto, last = False, 0.0
    print(f"saving to {out} ({n} already). SPACE save, A auto, Q quit")
    for _, f in ty.frames(a):
        x = ty.prep(f, a.frac); sharp = ty.sharpness(x)
        save = False
        k = cv2.waitKey(1) & 0xFF
        if k == ord("q"): break
        if k == ord("a"): auto = not auto
        if k == ord(" "): save = True
        if auto and time.time() - last >= a.every and sharp >= a.min_sharp: save = True
        if save:
            cv2.imwrite(os.path.join(out, f"{n:04d}.jpg"), x, [cv2.IMWRITE_JPEG_QUALITY, 95]); n += 1; last = time.time()
        view = f.copy(); h, w = view.shape[:2]; s = int(min(h, w) * a.frac)
        cv2.rectangle(view, ((w - s) // 2, (h - s) // 2), ((w + s) // 2, (h + s) // 2), (0, 255, 0), 2)
        cv2.putText(view, f"{a.fabric}/{a.piece}  saved {n}  sharp {sharp:.0f}{'  AUTO' if auto else ''}",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0) if sharp >= a.min_sharp else (0, 0, 255), 2)
        cv2.imshow("capture", view)
    cv2.destroyAllWindows()
    print(f"{n} photos in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
