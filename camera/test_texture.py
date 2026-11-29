"""
Self-check for camera/texture.py on synthetic photos (no camera, no dataset).
Four made-up "fabrics" (fine stripes, diagonal twill-like lines, checks, random fibres) in different colours.
Checks tiling, the enrolment store, the unknown threshold and that colour does not change the class.
With camera/texture_model.onnx present it also runs the real network (make it with texture_train.py).

  python camera/test_texture.py
"""
import os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texture as tx

H = W = 900
yy, xx = np.mgrid[0:H, 0:W]
PATTERNS = {
    "cotton": lambda r: np.sin(xx / 2.0 + r) > 0,                               # fine plain stripes
    "denim": lambda r: np.sin((xx + yy) / 3.0 + r) > 0,                          # diagonal twill lines
    "wool": lambda r: (np.sin(xx / 6.0 + r) > 0) ^ (np.sin(yy / 6.0) > 0),       # coarse checks
    "polyester": lambda r: np.random.default_rng(int(r * 100)).random((H, W)) > 0.5,  # random fibres
}


def photo(fabric, colour, r=0.0):
    m = PATTERNS[fabric](r).astype(np.float32)[..., None]
    c = np.array(colour, np.float32)
    return np.clip(m * c + (1 - m) * c * 0.45, 0, 255).astype(np.uint8)       # pattern in one dye colour


def fft_embed(x):
    """Stand-in network: radial/angle FFT energy of the first channel. Lets the logic be tested without ONNX."""
    out = []
    for t in x[:, 0]:
        f = np.abs(np.fft.fftshift(np.fft.fft2(t - t.mean())))
        fy, fx = np.mgrid[-112:112, -112:112]
        ang = (np.degrees(np.arctan2(fy, fx)) % 180 // 15).astype(int)
        rad = np.minimum(np.hypot(fy, fx) // 8, 13).astype(int)
        v = np.bincount((ang * 14 + rad).ravel(), weights=f.ravel(), minlength=12 * 14)
        out.append(v / (np.linalg.norm(v) + 1e-12))
    return np.array(out, np.float32)


def check(name, embed, thresh):
    store = os.path.join(tempfile.mkdtemp(), "enrol.npz")
    emb, labels = [], []
    for f in tx.CLASSES:                                   # enrol 3 photos per fabric, all in RED
        for r in (0.0, 0.7, 1.4):
            emb.append(tx.photo_vector(embed, photo(f, (200, 40, 40), r), 448)); labels.append(f)
    tx.save_store(store, np.stack(emb), labels, 448)
    E, L, tp = tx.load_store(store)
    assert E.shape == (12, len(emb[0])) and tp == 448 and list(L) == labels, "store round trip"
    ok = 0
    for f in tx.CLASSES:                                   # classify new photos in a different colour (BLUE)
        got, best, _ = tx.classify(tx.photo_vector(embed, photo(f, (30, 60, 210), 2.1), tp), E, L, thresh)
        ok += got == f
        print(f"  [{name}] {f:9s} -> {got:9s} similarity {best:.3f}")
    return ok


def main():
    t = tx.tiles(photo("cotton", (200, 200, 200)))
    assert t.shape == (9, 3, 224, 224) and t.dtype == np.float32, t.shape
    assert tx.tiles(np.zeros((300, 400, 3), np.uint8)).shape == (9, 3, 224, 224), "small photo still tiles"
    try: tx.classify(np.ones(4, np.float32), np.zeros((0, 4), np.float32), np.array([]), 0.5); raise SystemExit("FAIL empty store")
    except ValueError: pass
    flat = np.full((H, W, 3), 128, np.uint8)               # featureless photo: must not pass a high threshold
    E = np.stack([tx.photo_vector(fft_embed, photo(f, (200, 40, 40)), 448) for f in tx.CLASSES])
    assert tx.classify(tx.photo_vector(fft_embed, flat, 448), E, np.array(tx.CLASSES), 0.99)[0] == "unknown"

    fails = 4 - check("fft stand-in", fft_embed, 0.5)
    model = os.path.join(os.path.dirname(os.path.abspath(__file__)), "texture_model.onnx")
    if os.path.exists(model):
        n = check("onnx model", tx.Embedder(model), 0.5)
        print(f"  onnx model: {n}/4 synthetic fabrics right (information only: real fabric photos decide)")
    else:
        print("  texture_model.onnx not found: skipped the real-network check")
    print("PASS" if fails == 0 else f"FAIL ({fails} wrong with the stand-in)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
