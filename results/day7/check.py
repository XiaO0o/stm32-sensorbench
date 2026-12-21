"""Verify a replay against the Day 7 serial capture and draw its interval distribution."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from matplotlib import rc_context
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
TARGET_MS = 1000 / 52


def check(run):
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((run / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name} differs from the serial capture")
    info = json.loads((run / "summary.json").read_text())
    original = json.loads((HERE / "summary.json").read_text())
    if not info["complete"] or info["counts"] != original["counts"]:
        raise ValueError("Incomplete replay or changed counts")

    with (run / "samples.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    times = np.array([int(r["t_us"]) for r in rows])
    seq = np.array([int(r["seq"]) for r in rows])
    if len({r["boot_id"] for r in rows}) != 1 or not np.all(np.diff(seq) == 1):
        raise ValueError("Expected one continuous sequence")
    dt = np.diff(times)
    if np.any(dt <= 0) or dt.sum() < 10_000_000:
        raise ValueError("Expected at least ten seconds of increasing MCU time")
    if not np.array_equal(dt, [int(r["dt_us"]) for r in rows[1:]]):
        raise ValueError("CSV intervals differ from timestamp differences")

    ms = dt / 1000
    error = abs(ms - TARGET_MS)
    print(f"{len(rows)} frames, {dt.sum() / 1e6:.6f} s, {1000 / ms.mean():.6f} Hz")
    print(f"Mean {ms.mean():.6f} ms, pauses above 2T: {sum(ms > 2 * TARGET_MS)}")
    print("Absolute error P95 and max (ms):", np.percentile(error, [95, 100], method="linear"))
    return ms


def draw(ms, run):
    levels, counts = np.unique(ms, return_counts=True)
    fig = Figure(figsize=(7.2, 2.55))
    trace, dist = fig.subplots(1, 2, sharey=True, width_ratios=[2, 1])
    fig.subplots_adjust(left=.12, right=.98, bottom=.24, top=.82, wspace=.12)
    blue, ink = "#00669B", "#182938"
    for ax in (trace, dist):
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0, labelsize=9, pad=5)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#D9E0E5", linewidth=.7)
        ax.axhline(TARGET_MS, ls="--", lw=1, color="#BB4B0A")
    trace.set_title("(a)  First 48 intervals", loc="left", weight="bold", fontsize=11)
    trace.set_ylabel("MCU interval (ms)")
    trace.set_yticks(levels)
    trace.set_ylim(17.65, 19.62)
    trace.text(1, TARGET_MS + .08, "52 Hz reference  ·  19.231 ms", color="#A23F07", fontsize=9)
    trace.scatter(np.arange(1, 49), ms[:48], s=13, color=blue)
    trace.set_xticks([1, 8, 16, 24, 32, 40, 48])
    trace.set_xlabel("Interval index")
    dist.set_title(f"(b)  All {len(ms)} intervals", loc="left", weight="bold", fontsize=11)
    dist.barh(levels, counts, height=.14, color=blue)
    dist.set_xlim(0, len(ms) * 1.14)
    dist.set_xticks([0, 200, 400, 600, 800])
    dist.set_xlabel("Count")
    for level, count in zip(levels, counts):
        dist.text(count + 25, level, str(count), va="center", color=ink, fontsize=9)
    fig.savefig(run / "intervals.png", dpi=300, bbox_inches="tight", pad_inches=.1)
    fig.savefig(run / "intervals.svg", metadata={"Date": None}, bbox_inches="tight")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Day 7 host.capture replay directory")
    directory = parser.parse_args().run
    with rc_context({"font.family": "DejaVu Serif", "svg.hashsalt": "sensorbench-day7"}):
        draw(check(directory), directory)
