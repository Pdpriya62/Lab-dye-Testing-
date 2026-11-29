"""
Sample QR label: decode it from the camera photo and set the rig's sample ID (edge_ai.md to-do, QR decode).

The QR text is untrusted (anyone can print a label): it is sent only as "ID <text>", and only when it
passes the same rule as the firmware and the app (1-24 letters, digits, space, _ . -).
qr_mask() gives the label area so colour, levelness and texture can leave it out.

  pip install opencv-python numpy paho-mqtt
  python camera/qr.py --file photo.jpg                 # print the decoded ID
  python camera/qr.py --file photo.jpg --send          # also publish "ID <code>" to rvu/team11/labdip/cmd
"""
import argparse, re, sys
import numpy as np

ID_RE = re.compile(r"[A-Za-z0-9 _.-]{1,24}")         # same as runCommand() okText and the app's RigCommands


def decode(bgr):
    """(text, corners 4x2) of the first QR code in the photo, or (None, None)."""
    import cv2
    text, pts, _ = cv2.QRCodeDetector().detectAndDecode(bgr)
    if not text or pts is None: return None, None
    return text, pts.reshape(-1, 2)


def valid_id(text):
    """The sample ID to send, or None. No trimming of inner characters: a bad label is rejected, not repaired."""
    t = (text or "").strip()
    return t if ID_RE.fullmatch(t) else None


def qr_mask(shape, corners, margin=0.25):
    """Boolean mask (True = QR label) of the label quad grown by margin of its size on each side."""
    import cv2
    m = np.zeros(shape[:2], np.uint8)
    if corners is not None:
        c = corners.mean(0)
        quad = (c + (corners - c) * (1 + 2 * margin)).round().astype(np.int32)
        cv2.fillConvexPoly(m, quad, 1)
    return m.astype(bool)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", required=True)
    ap.add_argument("--send", action="store_true", help="publish ID <code> to the rig")
    ap.add_argument("--broker", default="broker.hivemq.com")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--topic", default="rvu/team11/labdip/cmd")
    a = ap.parse_args(argv)
    import cv2
    img = cv2.imread(a.file, cv2.IMREAD_COLOR)
    if img is None: ap.error(f"cannot read image {a.file}")
    text, corners = decode(img)
    if text is None: print("no QR code found"); return 1
    sid = valid_id(text)
    if sid is None: print(f"QR text rejected (needs 1-24 letters, digits, space, _ . -): {text[:40]!r}"); return 1
    print(f"sample ID {sid}")
    if a.send:
        import paho.mqtt.client as mqtt
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        c.connect(a.broker, a.port); c.loop_start()
        info = c.publish(a.topic, f"ID {sid}", qos=1); info.wait_for_publish(5)
        c.loop_stop(); c.disconnect()
        print(f"sent 'ID {sid}' to {a.topic}" if info.is_published() else "publish not confirmed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
