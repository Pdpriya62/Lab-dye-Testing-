"""
Make the texture model for camera/texture.py (edge_ai.md item 4). Runs on the laptop (or Colab), not the Pi.

MobileNetV3-Small with ImageNet weights. With --data it is fine-tuned on public fabric photos first;
without --data the ImageNet network is exported as is (works with enrolment, less accurate).
Output: texture_model.onnx, which maps a grayscale photo tile to an L2-normalised feature vector.

  pip install torch torchvision onnx onnxruntime pillow scikit-learn
  python camera/texture_train.py                                     # ImageNet only, no dataset needed
  python camera/texture_train.py --data fabrics_4class --epochs 8    # fine-tune on public photos

--data layout: one folder per class, one sub-folder per garment / fabric piece:
  fabrics_4class/cotton/<piece_id>/*.png   (also denim, wool, polyester; optional "other")
The validation split holds out whole pieces, so crops of one garment never sit in both train and test.
Downloaded datasets are untrusted: images that fail to open are skipped.
"""
import argparse, os, random, sys
import numpy as np, torch, torch.nn as nn
from torchvision import models, transforms as T
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = ("cotton", "denim", "wool", "polyester", "other")
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
EXT = (".png", ".jpg", ".jpeg", ".bmp")


class Embed(nn.Module):
    """Backbone without the ImageNet classifier: (N,3,224,224) to (N,576) unit vectors."""
    def __init__(self, net):
        super().__init__(); self.features, self.pool = net.features, net.avgpool
    def forward(self, x):
        return nn.functional.normalize(self.pool(self.features(x)).flatten(1), dim=1)


def scan(root):
    """[(path, class_index, piece)] from root/<class>/<piece>/*."""
    items = []
    for ci, c in enumerate(CLASSES):
        cdir = os.path.join(root, c)
        if not os.path.isdir(cdir): continue
        for piece in sorted(os.listdir(cdir)):
            pdir = os.path.join(cdir, piece)
            if not os.path.isdir(pdir): continue
            items += [(os.path.join(pdir, f), ci, f"{c}/{piece}") for f in sorted(os.listdir(pdir)) if f.lower().endswith(EXT)]
    return items


def split_by_piece(items, val_frac, seed=0):
    """Hold out val_frac of the pieces of every class (at least one piece when a class has 2+)."""
    rng, val = random.Random(seed), set()
    for ci in {i[1] for i in items}:
        pieces = sorted({i[2] for i in items if i[1] == ci})
        rng.shuffle(pieces)
        if len(pieces) > 1: val |= set(pieces[:max(1, round(len(pieces) * val_frac))])
    return [i for i in items if i[2] not in val], [i for i in items if i[2] in val]


class DS(torch.utils.data.Dataset):
    def __init__(self, items, tf): self.items, self.tf = items, tf
    def __len__(self): return len(self.items)
    def __getitem__(self, k):
        p, y, _ = self.items[k]
        try:
            with Image.open(p) as im: x = self.tf(im.convert("RGB"))
        except Exception:                     # broken or hostile file: skip it as an all-zero tile, label -1
            return torch.zeros(3, 224, 224), -1
        return x, y


def train_tf():
    # Grayscale = colour cannot decide. Zoom, blur and light jitter = narrow the gap to the Pi camera.
    return T.Compose([T.RandomResizedCrop(224, scale=(0.15, 1.0), ratio=(0.8, 1.25)), T.Grayscale(3),
                      T.RandomHorizontalFlip(), T.RandomVerticalFlip(), T.RandomApply([T.RandomRotation(90)], p=0.5),
                      T.ColorJitter(brightness=0.4, contrast=0.4), T.RandomApply([T.GaussianBlur(5, (0.1, 2.0))], p=0.3),
                      T.ToTensor(), T.Normalize(MEAN, STD)])


def eval_tf():
    return T.Compose([T.Resize(256), T.CenterCrop(224), T.Grayscale(3), T.ToTensor(), T.Normalize(MEAN, STD)])


@torch.no_grad()
def vectors(embed, items, bs=64):
    dl = torch.utils.data.DataLoader(DS(items, eval_tf()), batch_size=bs)
    V, Y = [], []
    for x, y in dl:
        keep = y >= 0; V.append(embed(x[keep])); Y.append(y[keep])
    return torch.cat(V).numpy(), torch.cat(Y).numpy()


def centroid_accuracy(embed, tr, va):
    """What enrolment does: label = most similar class centre (centres from training pieces)."""
    Vt, Yt = vectors(embed, tr); Vv, Yv = vectors(embed, va)
    cls = sorted(set(Yt))
    C = np.stack([Vt[Yt == c].mean(0) for c in cls]); C /= np.linalg.norm(C, axis=1, keepdims=True)
    pred = np.array(cls)[(Vv @ C.T).argmax(1)]
    return float((pred == Yv).mean()), len(Yv)


def fine_tune(net, tr, epochs, lr):
    ncls = len(CLASSES)
    head = nn.Linear(576, ncls)
    feat = Embed(net)
    opt = torch.optim.AdamW(list(feat.parameters()) + list(head.parameters()), lr=lr, weight_decay=1e-4)
    dl = torch.utils.data.DataLoader(DS(tr, train_tf()), batch_size=32, shuffle=True)
    lossf = nn.CrossEntropyLoss(ignore_index=-1)
    for ep in range(epochs):
        feat.train(); tot = n = 0
        for x, y in dl:
            loss = lossf(head(feat(x) * 10.0), y)      # scaled cosine logits keep the vectors good for enrolment
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(y); n += len(y)
        print(f"epoch {ep + 1}/{epochs}  loss {tot / max(n, 1):.3f}")
    feat.eval()
    return feat


def export(embed, path):
    embed.eval()
    x = torch.randn(2, 3, 224, 224)
    torch.onnx.export(embed, x, path, input_names=["image"], output_names=["vector"],
                      dynamic_axes={"image": {0: "n"}, "vector": {0: "n"}}, opset_version=17, dynamo=False)
    import onnxruntime as ort                          # check the file gives the same vectors as PyTorch
    out = ort.InferenceSession(path, providers=["CPUExecutionProvider"]).run(None, {"image": x.numpy()})[0]
    with torch.no_grad(): ref = embed(x).numpy()
    assert np.allclose(out, ref, atol=1e-4), "ONNX output differs from PyTorch"
    print(f"saved {path} ({os.path.getsize(path) / 1e6:.1f} MB), ONNX check passed")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", help="folder laid out as <class>/<piece>/<image>")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--val-frac", type=float, default=0.2)
    ap.add_argument("--out", default=os.path.join(HERE, "texture_model.onnx"))
    a = ap.parse_args(argv)
    torch.manual_seed(0)

    net = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.IMAGENET1K_V1)
    embed = Embed(net).eval()
    if a.data:
        items = scan(a.data)
        if not items: ap.error(f"no images found in {a.data}/<class>/<piece>/ (classes: {', '.join(CLASSES)})")
        tr, va = split_by_piece(items, a.val_frac)
        for ci, c in enumerate(CLASSES):
            n_tr, n_va = sum(i[1] == ci for i in tr), sum(i[1] == ci for i in va)
            if n_tr or n_va: print(f"{c}: {n_tr} train / {n_va} val images")
        if va: print("ImageNet only, held-out pieces, centroid accuracy: %.3f (n=%d)" % centroid_accuracy(embed, tr, va))
        embed = fine_tune(net, tr, a.epochs, a.lr)
        if va: print("Fine-tuned, held-out pieces, centroid accuracy:  %.3f (n=%d)" % centroid_accuracy(embed, tr, va))
    export(embed, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
