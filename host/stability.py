"""Replay the three queued stability profiles and report their time history."""

import argparse
from pathlib import Path

import numpy as np

from .benchmark import require
from .compare import checked_run, run_row, sample_rows, write_rows

ORDER = (26, 104, 52)
BIN_S = 10


def time_bins(samples, run_id, result):
    """Assign intervals to their later sample without creating new adjacency."""
    hz = result["nominal_hz"]
    start = result["start_us"]
    count = result["measured_s"] // BIN_S
    intervals = [[] for _ in range(count)]
    deliveries = [0] * count
    seen = set()
    for sample in samples:
        i = (int(sample["t_us"]) - start) // (BIN_S * 1_000_000)
        require(0 <= i < count, "sample outside measurement")
        seq = int(sample["seq"])
        if seq not in seen:
            deliveries[i] += 1
            seen.add(seq)
        if sample["dt_us"]:
            intervals[i].append(int(sample["dt_us"]))

    rows = []
    for i, times in enumerate(intervals):
        dt = np.asarray(times, dtype=float) / 1000
        error = np.abs(dt - 1000 / hz)
        rows.append(dict(run_id=run_id, nominal_hz=hz, start_s=i * BIN_S, end_s=(i + 1) * BIN_S,
                         delivered=deliveries[i], delivered_hz=deliveries[i] / BIN_S,
                         eligible=len(times), pauses=int(np.sum(dt > 2000 / hz)),
                         p95_ms=float(np.percentile(error, 95, method="linear")) if times else None,
                         max_ms=float(error.max()) if times else None))
    for key in ("delivered", "eligible", "pauses"):
        require(sum(row[key] for row in rows) == result["metrics"][key], f"bin mismatch: {key}")
    return rows


def check_runs(root):
    """Require one complete recording per profile, using the same queued image."""
    folders = [path.parent for path in sorted(root.glob("*/run.json"))]
    require(len(folders) == len(ORDER), "expected three stability runs")
    runs, bins = [], []
    build = None
    for folder in folders:
        meta, result = checked_run(folder, stability=True)
        hz = meta["nominal_hz"]
        require(meta["board"] == "b_u585i_iot02a" and meta["imu"] == "ISM330DHCX"
                and meta["uart"] == "115200 8N1" and meta["accel_range_g"] == 4
                and meta["gyro_range_dps"] == 500, "unexpected hardware settings")
        if build is None:
            build = meta["build"]
        require(meta["build"] == build and "stability.conf" in build["inputs"],
                "inconsistent firmware")
        runs.append(dict(**run_row(meta, result), nominal_hz=hz,
                         measured_s=result["measured_s"], resets=result["resets"],
                         ctrl1_xl=hex(result["ctrl1_xl"]), ctrl2_g=hex(result["ctrl2_g"])))
        bins.extend(time_bins(sample_rows(folder), folder.name, result))

    runs.sort(key=lambda r: r["order"])
    require([(r["order"], r["nominal_hz"]) for r in runs] == list(enumerate(ORDER, 1)),
            "unexpected run order or rate")
    bins.sort(key=lambda r: (ORDER.index(r["nominal_hz"]), r["start_s"]))
    return runs, bins


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runs", type=Path, help="Directory containing three accepted runs")
    cli.add_argument("--out", type=Path, required=True, help="New output directory")
    args = cli.parse_args()
    runs, bins = check_runs(args.runs)
    args.out.mkdir(parents=True, exist_ok=False)
    write_rows(args.out / "runs.csv", runs)
    write_rows(args.out / "windows.csv", bins)
    from .stability_plot import draw_stability
    draw_stability(args.runs, runs, bins, args.out)
    print(f"Replayed {len(runs)} runs and verified {len(bins)} windows of {BIN_S} s each.")


if __name__ == "__main__":
    main()
