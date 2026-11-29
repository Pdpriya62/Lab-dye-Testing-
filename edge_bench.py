"""
Edge metrics for the Raspberry Pi models (edge_ai.md item 11): run it ON the device being measured.
Reports model size, latency per photo and peak RAM. Run the same command on the laptop for the comparison.
The ESP32 side is edge_bench_esp32/edge_bench_esp32.ino.

  python edge_bench.py                         # texture model, 50 photos
  python edge_bench.py --runs 200 --out results/edge_metrics.csv
"""
import argparse, csv, datetime, os, platform, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "camera"))


def peak_ram_mb():
    try:
        import resource                                   # Linux / Pi: ru_maxrss in kB
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except ImportError:
        try:
            import psutil                                 # Windows: optional
            return psutil.Process().memory_info().peak_wset / 2**20
        except Exception:
            return float("nan")


def bench_texture(model, runs):
    import texture as tx
    rng = np.random.default_rng(0)
    photo = rng.integers(0, 256, (2464, 3280, 3), dtype=np.uint8)   # Pi camera v2 full-resolution size
    t0 = time.perf_counter(); embed = tx.Embedder(model); load_ms = (time.perf_counter() - t0) * 1e3
    tx.photo_vector(embed, photo, 448)                                # warm-up
    pre, inf = [], []
    for _ in range(runs):
        t0 = time.perf_counter(); tiles = tx.tiles(photo, 448); t1 = time.perf_counter()
        embed(tiles); t2 = time.perf_counter()
        pre.append((t1 - t0) * 1e3); inf.append((t2 - t1) * 1e3)
    tot = np.add(pre, inf)
    return dict(model="texture (MobileNetV3-Small, 9 tiles)", size_mb=round(os.path.getsize(model) / 1e6, 2),
                load_ms=round(load_ms, 1), preprocess_ms=round(float(np.median(pre)), 1),
                inference_ms=round(float(np.median(inf)), 1), total_ms_median=round(float(np.median(tot)), 1),
                total_ms_p90=round(float(np.percentile(tot, 90)), 1), peak_ram_mb=round(peak_ram_mb(), 1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--texture-model", default=os.path.join(HERE, "camera", "texture_model.onnx"))
    ap.add_argument("--runs", type=int, default=50)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "edge_metrics.csv"))
    a = ap.parse_args(argv)
    if not os.path.exists(a.texture_model): ap.error(f"{a.texture_model} not found (python camera/texture_train.py)")
    row = dict(date=datetime.date.today().isoformat(), device=f"{platform.node()} {platform.machine()}",
               cpu=platform.processor() or platform.machine(), python=platform.python_version(),
               **bench_texture(a.texture_model, a.runs))
    for k, v in row.items(): print(f"{k:16s} {v}")
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    new = not os.path.exists(a.out)
    with open(a.out, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row)); new and w.writeheader(); w.writerow(row)
    print(f"appended to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
