"""
Wet-to-dry colour model (edge_ai.md item 12): predict the DRY Lab of a swatch from its WET Lab.

Data: allbardata.csv, real external data shared by the author of the Fibers 2025 wet-to-dry paper
(doi 10.3390/fib13040047). Gitignored: do not publish it or this model without the author's permission.
Columns: sample, L, a, b (dry), pressure (squeeze), W-L, W-a, W-b (wet). The file is untrusted input.

Cross-validation is GROUPED BY BATCH (sample before the last "_" or "-"): a batch holds near-identical replicate
swatches, and a random split would leak them into the test fold and give falsely good scores.

  pip install pandas numpy scikit-learn
  python wet_dry.py                       # compare models, write results/wet_dry_metrics.csv
  python wet_dry.py --export poly3        # also write the C model results/wet_dry_model.h for the ESP32
  python wet_dry.py --export poly3 --header edge_bench_esp32/wet_dry_model.h   # for the ESP32 benchmark
  options: --data allbardata.csv  --no-pressure (model for when the squeeze pressure is unknown)

The model expects TRUE Lab (spectrophotometer scale). The TCS34725 does not read true Lab yet
(white paper reads L ~55): only use it on rig readings after the TCS two-point calibration.
"""
import argparse, os, sys, time
import numpy as np, pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "camera"))
from cam_capture import de2000                     # same CIEDE2000 as the camera station

WET, DRY = ["W-L", "W-a", "W-b"], ["L", "a", "b"]
RANGES = {"L": (0, 100), "W-L": (0, 100), "a": (-128, 128), "b": (-128, 128),
          "W-a": (-128, 128), "W-b": (-128, 128), "pressure": (0, 20)}


def load(path):
    """Read and validate. Bad rows are dropped and counted, never repaired."""
    df = pd.read_csv(path, dtype={"sample": str})
    miss = [c for c in ["sample", *RANGES] if c not in df.columns]
    if miss: raise SystemExit(f"{path}: missing columns {miss}")
    n0 = len(df)
    for c, (lo, hi) in RANGES.items():
        df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df[df[c].between(lo, hi)]
    df = df[df["sample"].str.fullmatch(r"[A-Za-z0-9]+[_-][A-Za-z0-9]+", na=False)].copy()   # one batch uses "-"
    if n0 - len(df): print(f"dropped {n0 - len(df)} invalid rows of {n0}")
    df["batch"] = df["sample"].str.replace(r"[_-][A-Za-z0-9]+$", "", regex=True)
    return df.reset_index(drop=True)


def models():
    poly = lambda d, alpha: make_pipeline(StandardScaler(), PolynomialFeatures(d), Ridge(alpha=alpha))
    return {
        "none (wet = dry)": None,
        "linear": make_pipeline(StandardScaler(), LinearRegression()),
        "poly2": poly(2, 1.0),
        "poly3": poly(3, 1.0),
        "rf_small (30 trees, depth 8)": RandomForestRegressor(30, max_depth=8, random_state=0, n_jobs=-1),
        "rf_large (300 trees)": RandomForestRegressor(300, random_state=0, n_jobs=-1),
    }


def errors(pred, true):
    e76 = np.sqrt(((pred - true) ** 2).sum(1))
    e00 = np.array([de2000(tuple(t), tuple(p)) for p, t in zip(pred, true)])
    return e76, e00


def evaluate(df, feats, folds=5):
    X, Y, g = df[feats].values, df[DRY].values, df["batch"].values
    rows = []
    for name, m in models().items():
        if m is None: P = df[WET].values                          # baseline: use the wet reading as is
        else:
            P = np.zeros_like(Y)
            for tr, te in GroupKFold(folds).split(X, Y, g):
                P[te] = m.fit(X[tr], Y[tr]).predict(X[te])
        e76, e00 = errors(P, Y)
        rows.append(dict(model=name, features="+".join(feats), dE76_mean=e76.mean(), dE76_median=np.median(e76),
                         dE76_p90=np.percentile(e76, 90), dE2000_mean=e00.mean(), dE2000_median=np.median(e00),
                         dE2000_p90=np.percentile(e00, 90), within_1_dE2000_pct=(e00 <= 1).mean() * 100))
        print(f"  {name:30s} dE2000 mean {e00.mean():5.2f}  median {np.median(e00):5.2f}  p90 {np.percentile(e00, 90):5.2f}"
              f"   dE76 mean {e76.mean():5.2f}")
    return rows


def export_poly(df, feats, degree, path):
    """Fit on all data; write a C header with plain float coefficients (no library on the ESP32)."""
    m = make_pipeline(StandardScaler(), PolynomialFeatures(degree), Ridge(alpha=1.0)).fit(df[feats].values, df[DRY].values)
    sc, pf, rg = m.steps[0][1], m.steps[1][1], m.steps[2][1]
    P = pf.powers_                                                # (terms, n_features) exponents
    def f(v):                                                     # C float literal: "0f" is invalid, "0.0f" is not
        s = f"{v:.8g}"
        return (s if any(c in s for c in ".en") else s + ".0") + "f"
    args = ", ".join(f"float x{i}" for i in range(len(feats)))
    lines = [
        "// Wet-to-dry colour model, generated by wet_dry.py. Do not edit by hand.",
        f"// Inputs: {', '.join(feats)} (wet Lab, true-Lab scale{', squeeze pressure' if 'pressure' in feats else ''}).",
        "// Output: predicted dry L, a, b. Trained on allbardata.csv (real external data, paper author's permission",
        "// needed before publishing). Only valid on TCS readings after the true-Lab two-point calibration.",
        "#pragma once",
        f"static const float WD_MEAN[{len(feats)}] = {{{', '.join(f(v) for v in sc.mean_)}}};",
        f"static const float WD_SCALE[{len(feats)}] = {{{', '.join(f(v) for v in sc.scale_)}}};",
        f"static const unsigned char WD_POW[{len(P)}][{len(feats)}] = {{{', '.join('{' + ','.join(map(str, p)) + '}' for p in P)}}};",
        f"static const float WD_COEF[3][{len(P)}] = {{" + ", ".join('{' + ', '.join(f(v) for v in row) + '}' for row in rg.coef_) + "};",
        f"static const float WD_ICPT[3] = {{{', '.join(f(v) for v in rg.intercept_)}}};",
        f"static inline void wetToDry({args}, float out[3]) {{",
        f"  float z[{len(feats)}] = {{{', '.join(f'(x{i} - WD_MEAN[{i}]) / WD_SCALE[{i}]' for i in range(len(feats)))}}};",
        "  for (int k = 0; k < 3; k++) out[k] = WD_ICPT[k];",
        f"  for (int t = 0; t < {len(P)}; t++) {{",
        "    float term = 1.0f;",
        f"    for (int i = 0; i < {len(feats)}; i++) for (int e = 0; e < WD_POW[t][i]; e++) term *= z[i];",
        "    for (int k = 0; k < 3; k++) out[k] += WD_COEF[k][t] * term;",
        "  }",
        "}",
    ]
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    open(path, "w", newline="\n").write("\n".join(lines) + "\n")
    nbytes = 4 * (2 * len(feats) + 3 * len(P) + 3) + len(P) * len(feats)
    t = time.perf_counter(); m.predict(df[feats].values); us = (time.perf_counter() - t) / len(df) * 1e6
    print(f"saved {path}: {len(P)} terms, ~{nbytes} bytes of constants; laptop Python {us:.1f} us/sample (ESP32: measure)")
    return m


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="allbardata.csv")
    ap.add_argument("--export", choices=["poly2", "poly3"], help="write the C model for the ESP32")
    ap.add_argument("--no-pressure", action="store_true", help="exported model without the pressure input")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--header", help="C header path (default: <out-dir>/wet_dry_model.h)")
    a = ap.parse_args(argv)
    if not os.path.exists(a.data): ap.error(f"{a.data} not found (it is gitignored: copy it in locally)")

    df = load(a.data)
    print(f"{len(df)} rows, {df['sample'].nunique()} swatches, {df['batch'].nunique()} batches, "
          f"pressures {sorted(df['pressure'].unique())}")
    rows = []
    for feats in (WET + ["pressure"], WET):
        print(f"\nGrouped 5-fold CV by batch, inputs {' + '.join(feats)}:")
        rows += evaluate(df, feats)
    os.makedirs(a.out_dir, exist_ok=True)
    pd.DataFrame(rows).round(3).to_csv(os.path.join(a.out_dir, "wet_dry_metrics.csv"), index=False)
    print(f"\nmetrics saved to {os.path.join(a.out_dir, 'wet_dry_metrics.csv')}")
    if a.export:
        export_poly(df, WET if a.no_pressure else WET + ["pressure"], int(a.export[-1]),
                    a.header or os.path.join(a.out_dir, "wet_dry_model.h"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
