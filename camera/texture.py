"""
Fabric texture recognition from a camera photo (edge_ai.md item 4). Runs on the Raspberry Pi or the laptop.

A pre-trained network (texture_model.onnx, made by texture_train.py) turns each photo into a feature vector.
Enrolment stores a few vectors per demo fabric; a new photo gets the label of the most similar enrolled
fabric, or "unknown" when nothing is similar enough. Input is grayscale, so the dye colour cannot decide
the class. Enrol and classify with the same camera, box and light.

  pip install onnxruntime opencv-python numpy
  python camera/texture.py enrol --fabric cotton --file c1.jpg c2.jpg c3.jpg     # 3 photos per fabric
  python camera/texture.py classify --file new.jpg
  python camera/texture.py list
On the Pi, take the photo first, e.g.  rpicam-still -n -o new.jpg
"""
import argparse, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = ("cotton", "denim", "wool", "polyester")
SIZE = 224                                    # network input size
MEAN = np.array([0.485, 0.456, 0.406], np.float32).reshape(3, 1, 1)   # ImageNet, same as texture_train.py
STD = np.array([0.229, 0.224, 0.225], np.float32).reshape(3, 1, 1)


def tiles(bgr, tile_px=448, grid=3, frac=0.8):
    """Grayscale grid of tile_px squares from the central frac of the photo, each resized to SIZE.
    Fixed tile_px keeps the weave at the same scale for enrolment and classification."""
    import cv2
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
    h, w = gray.shape
    side = int(min(h, w) * frac)
    if side < tile_px: tile_px = side // grid          # small photo: shrink tiles, keep the grid
    if tile_px < 32: raise ValueError(f"photo too small ({w}x{h})")
    y0, x0 = (h - side) // 2, (w - side) // 2
    step = (side - tile_px) // max(grid - 1, 1)
    out = []
    for i in range(grid):
        for j in range(grid):
            t = gray[y0 + i * step:y0 + i * step + tile_px, x0 + j * step:x0 + j * step + tile_px]
            t = cv2.resize(t, (SIZE, SIZE), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            out.append((np.repeat(t[None], 3, 0) - MEAN) / STD)
    return np.stack(out).astype(np.float32)


class Embedder:
    """ONNX model: (N,3,224,224) float32 in, (N,D) L2-normalised vectors out."""
    def __init__(self, path):
        import onnxruntime as ort
        self.s = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
        self.inp = self.s.get_inputs()[0].name
    def __call__(self, x):
        return self.s.run(None, {self.inp: x})[0]


def photo_vector(embed, bgr, tile_px):
    v = embed(tiles(bgr, tile_px)).mean(0)
    return v / (np.linalg.norm(v) + 1e-12)


def load_store(path):
    if not os.path.exists(path): return np.zeros((0, 0), np.float32), np.array([], dtype="<U16"), None
    z = np.load(path, allow_pickle=False)                 # never unpickle: the file could be swapped
    return z["emb"].astype(np.float32), z["labels"].astype(str), int(z["tile_px"])


def save_store(path, emb, labels, tile_px):
    np.savez(path, emb=emb.astype(np.float32), labels=np.asarray(labels, dtype="<U16"), tile_px=np.int32(tile_px))


def classify(vec, emb, labels, thresh):
    """Best cosine similarity per enrolled fabric. Returns (label or 'unknown', best, {fabric: sim})."""
    if len(labels) == 0: raise ValueError("nothing enrolled yet: run enrol first")
    sims = emb @ vec
    per = {f: float(sims[labels == f].max()) for f in sorted(set(labels))}
    best = max(per, key=per.get)
    return (best if per[best] >= thresh else "unknown"), per[best], per


def read_image(path):
    import cv2
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None: raise ValueError(f"cannot read image {path}")
    return img


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["enrol", "classify", "list", "reset"])
    ap.add_argument("--file", nargs="+", default=[])
    ap.add_argument("--fabric", help="enrol: one of " + ", ".join(CLASSES))
    ap.add_argument("--model", default=os.path.join(HERE, "texture_model.onnx"))
    ap.add_argument("--store", default=os.path.join(HERE, "texture_enrol.npz"))
    ap.add_argument("--tile-px", type=int, default=448, help="tile size in camera pixels (fixed at first enrolment)")
    ap.add_argument("--thresh", type=float, default=0.80, help="min cosine similarity, else 'unknown'")
    a = ap.parse_args(argv)

    emb, labels, tile_px = load_store(a.store)
    if a.action == "list":
        for f in sorted(set(labels)): print(f"{f}: {(labels == f).sum()} photos")
        print(f"tile_px {tile_px}" if tile_px else "nothing enrolled"); return 0
    if a.action == "reset":
        if os.path.exists(a.store): os.remove(a.store)
        print("enrolment cleared"); return 0
    if not a.file: ap.error("--file is required")
    if not os.path.exists(a.model): ap.error(f"model not found: {a.model} (make it with texture_train.py)")
    embed = Embedder(a.model)
    tile_px = tile_px or a.tile_px

    if a.action == "enrol":
        if a.fabric not in CLASSES: ap.error("--fabric must be one of " + ", ".join(CLASSES))
        new = np.stack([photo_vector(embed, read_image(p), tile_px) for p in a.file])
        emb = new if emb.size == 0 else np.vstack([emb, new])
        labels = np.concatenate([labels, [a.fabric] * len(new)])
        save_store(a.store, emb, labels, tile_px)
        print(f"enrolled {len(new)} photos as {a.fabric}; store has {len(labels)} photos")
        return 0

    for p in a.file:
        label, best, per = classify(photo_vector(embed, read_image(p), tile_px), emb, labels, a.thresh)
        print(f"{os.path.basename(p)}: {label}  (similarity {best:.3f}; " +
              ", ".join(f"{f} {s:.3f}" for f, s in sorted(per.items(), key=lambda x: -x[1])) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
