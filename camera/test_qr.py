"""
Self-check for camera/qr.py: QR labels pasted on a synthetic fabric photo (no camera needed).

  python camera/test_qr.py
"""
import os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qr


def label_on_fabric(text, at=(40, 40), size=200):
    img = np.full((600, 800, 3), (40, 40, 190), np.uint8)                  # red fabric
    code = cv2.QRCodeEncoder.create().encode(text)
    code = cv2.resize(code, (size, size), interpolation=cv2.INTER_NEAREST)
    lab = np.full((size + 40, size + 40), 255, np.uint8); lab[20:-20, 20:-20] = code   # white quiet zone
    y, x = at; img[y:y + size + 40, x:x + size + 40] = cv2.cvtColor(lab, cv2.COLOR_GRAY2BGR)
    return img


def main():
    img = label_on_fabric("S001")
    text, corners = qr.decode(img)
    assert text == "S001" and qr.valid_id(text) == "S001", text
    m = qr.qr_mask(img.shape, corners)
    assert m[60:260, 60:260].all(), "mask covers the code"
    assert not m[400:, 500:].any(), "mask leaves the fabric"

    assert qr.decode(np.full((600, 800, 3), 128, np.uint8)) == (None, None), "no code, no ID"
    for bad in ["S001\nTARGET 0 0 0", "x" * 25, "ID;rm", "", "   "]:
        assert qr.valid_id(bad) is None, repr(bad)
    t, _ = qr.decode(label_on_fabric("S1\nBATH 130"))
    assert t and qr.valid_id(t) is None, "command injection via label is rejected"
    assert qr.valid_id(" LD-012_a.1 ") == "LD-012_a.1"
    print("PASS")


if __name__ == "__main__":
    main()
