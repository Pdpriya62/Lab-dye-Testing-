"""
Self-check for wet_dry.py on synthetic data (allbardata.csv is not needed).
Checks the CSV validation, the batch split, and that the generated C header gives the same dry Lab
as Python (compiled with gcc when it is installed).

  python test_wet_dry.py
"""
import os, shutil, subprocess, sys, tempfile
import numpy as np, pandas as pd
import wet_dry as wd

rng = np.random.default_rng(0)
tmp = tempfile.mkdtemp()

# synthetic wet/dry pairs: wet darker and more saturated, depends a little on pressure
n = 240
dry = np.c_[rng.uniform(30, 80, n), rng.uniform(-30, 55, n), rng.uniform(-40, 70, n)]
p = rng.choice([0.5, 1, 2, 4], n)
wet = np.c_[dry[:, 0] - 14 + p, dry[:, 1] * 1.1, dry[:, 2] * 1.15]
df = pd.DataFrame({"sample": [f"{'B%d' % (i // 15)}{'_' if i % 2 else '-'}{i % 15 + 1}" for i in range(n)],
                   "L": dry[:, 0], "a": dry[:, 1], "b": dry[:, 2], "pressure": p,
                   "W-L": wet[:, 0], "W-a": wet[:, 1], "W-b": wet[:, 2]})
bad = pd.DataFrame([{**df.iloc[0], "sample": "x;rm", "L": 50}, {**df.iloc[0], "L": 140}, {**df.iloc[0], "W-a": "abc"}])
csv = os.path.join(tmp, "d.csv"); pd.concat([df, bad]).to_csv(csv)

d = wd.load(csv)
assert len(d) == n, f"expected the 3 bad rows dropped, got {len(d)} rows"
assert d["batch"].nunique() == n // 15 and set(d["batch"]) == {f"B{i}" for i in range(n // 15)}, "batch from _ and -"

feats = wd.WET + ["pressure"]
hdr = os.path.join(tmp, "wet_dry_model.h")
m = wd.export_poly(d, feats, 3, hdr)
X = d[feats].values[:20]; ref = m.predict(X)

gcc = shutil.which("gcc")
if gcc:
    src = os.path.join(tmp, "t.c")
    rows = "\n".join("{%s}," % ", ".join(f"{v:.6f}f" for v in r) for r in X)
    open(src, "w").write(f'#include <stdio.h>\n#include "wet_dry_model.h"\nstatic const float X[][4] = {{\n{rows}\n}};\n'
                         "int main(void){ for (int i = 0; i < 20; i++) { float o[3]; wetToDry(X[i][0], X[i][1], X[i][2], X[i][3], o);"
                         ' printf("%f %f %f\\n", o[0], o[1], o[2]); } return 0; }\n')
    exe = os.path.join(tmp, "t.exe")
    subprocess.run([gcc, "-std=c99", "-Wall", "-Werror", "-O2", "-o", exe, src], check=True, cwd=tmp)
    out = np.array([list(map(float, l.split())) for l in subprocess.run([exe], capture_output=True, text=True, check=True).stdout.splitlines()])
    err = np.abs(out - ref).max()
    assert err < 0.01, f"C and Python differ by {err}"
    print(f"C header matches Python (max difference {err:.5f} Lab units)")
else:
    print("gcc not found: skipped the C compile check")
print("PASS")
