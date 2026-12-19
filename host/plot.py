"""Plot UART events and eligible MCU intervals in shared arrival order."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

TARGET_MS = 1000 / 52
BLUE = "#00669B"
ORANGE = "#C04C04"
INK = "#182938"
GRID = "#D9E0E5"

# Row position also identifies each event in monochrome.
EVENTS = {
    "start": "Start", "next": "In order", "gap": "Gap",
    "duplicate": "Duplicate", "late": "Late", "restart": "Restart",
    "ambiguous": "Ambiguous", "clock_discontinuity": "Clock break",
}


def timing_figure(rows, info) -> Figure:
    """Align each interval with its later record. Never sort or interpolate."""
    if not rows:
        raise ValueError("No valid frames to plot")

    x = np.arange(1, len(rows) + 1)
    events = np.array([r["event"].split(":")[0] for r in rows])
    ms = np.array([int(r["dt_us"]) / 1000 if r["dt_us"] else np.nan for r in rows])
    compact = len(rows) <= 8
    keys = [key for key in EVENTS if key in events]
    lanes = len(keys) + int(compact)
    fig = Figure(figsize=(7.2, 3.45 + 0.21 * lanes), facecolor="white")
    top, timing = fig.subplots(2, sharex=True, height_ratios=[lanes, 8])
    fig.subplots_adjust(left=.15, right=.96, top=.896, bottom=.17, hspace=.40)

    for ax in (top, timing):
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=GRID, lw=.55, linestyle=(0, (2, 3)))
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6, labelsize=9)
    top.set_xlim(.5, len(x) + .5)
    if compact:
        timing.set_xticks(x)
    else:
        timing.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=9))
    _reception(top, rows, info, events, keys, compact)
    _intervals(timing, x, ms, compact)
    return fig


def _reception(top, rows, info, events, keys, compact):
    top.set_ylim(len(keys) - .5, -.5 - int(compact))
    labels = [EVENTS[key] for key in keys]
    if compact:
        labels.insert(0, "Sequence")
        for i, row in enumerate(rows, start=1):
            top.text(i, -1, row["seq"], ha="center", va="center", weight="bold",
                     fontsize=9 if len(row["seq"]) <= 6 else 7, backgroundcolor="white")
    top.set_yticks(range(-int(compact), len(keys)), labels)
    for lane, key in enumerate(keys):
        top.axhline(lane, color=GRID, lw=.55)
        where = np.flatnonzero(events == key) + 1
        if compact:
            top.scatter(where, np.full(len(where), lane), s=32, zorder=3,
                        marker="o" if key in ("start", "next") else "s",
                        color=BLUE if key in ("start", "next") else INK)
        else:
            top.vlines(where, lane - .32, lane + .32, color=BLUE, lw=.7)
    status = info["source"]["kind"].capitalize() + "  ·  52 Hz reference"
    if not info["complete"]:
        status += " (incomplete)"
    top.set_title("(a)  Frame reception", loc="left", weight="bold", fontsize=11, pad=10)
    top.set_title(status, loc="right", fontsize=10, pad=10)


def _intervals(timing, x, ms, compact):
    valid = np.isfinite(ms)
    excluded = ~valid & (x > 1)
    pauses = ms > 2 * TARGET_MS
    timing.set_title("(b)  Acquisition intervals", loc="left", weight="bold", fontsize=11, pad=10)
    timing.set_title(f"{valid.sum()} eligible  ·  {excluded.sum()} excluded",
                     loc="right", fontsize=10, pad=10)
    timing.spines[["left", "bottom"]].set_visible(True)
    timing.tick_params(axis="y", length=3)
    limit = 1.21 * max(2 * TARGET_MS, ms[valid].max(initial=0))
    timing.set_ylim(0, limit)
    timing.yaxis.set_major_locator(MaxNLocator(nbins=7))
    timing.set_ylabel("MCU interval (ms)", fontsize=10)
    timing.set_xlabel("Frame arrival index", labelpad=6, fontsize=10)
    for factor, style, label in [(1, "--", "T"), (2, ":", "2T")]:
        timing.axhline(factor * TARGET_MS, color="#627382", linestyle=style, lw=.95)
        # On a very long stall both reference lines may be within one text height.
        if limit < 180:
            timing.text(1.012, factor * TARGET_MS, label, transform=timing.get_yaxis_transform(),
                        va="center", fontsize=9, style="italic")
    # An exclusion is a classification, not a zero-duration measurement.
    if excluded.any():
        timing.tick_params(axis="x", pad=20)
        timing.text(-.015, -.09, "Excluded", transform=timing.transAxes,
                    ha="right", va="center", fontsize=9)
        timing.scatter(x[excluded], np.full(excluded.sum(), -.09), marker="x",
                       transform=timing.get_xaxis_transform(), clip_on=False,
                       color="#566371", s=23 if compact else 8, lw=1.1, gid="excluded")
    for mask, color, symbol, group in [(valid & ~pauses, BLUE, "o", "regular"),
                                        (pauses, ORANGE, "D", "pauses")]:
        timing.scatter(x[mask], ms[mask], marker=symbol, color=color,
                       s=42 if compact else 10, zorder=3, gid=group)
        if compact and ms[valid].max(initial=0) < 1000:
            for i in np.flatnonzero(mask):
                timing.annotate(f"{ms[i]:.3f} ms", (x[i], ms[i]), (0, 8),
                                textcoords="offset points", ha="center",
                                fontsize=8 if len(x) == 8 else 9, weight="bold", color=color)


def plot_run(run: Path) -> Path:
    info = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    with (run / "samples.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    path = run / "timing.png"
    with rc_context({"font.family": "DejaVu Serif", "text.color": INK,
                     "axes.labelcolor": INK, "axes.edgecolor": INK,
                     "xtick.color": INK, "ytick.color": INK,
                     "svg.hashsalt": "sensorbench-uart-v1"}):
        fig = timing_figure(rows, info)
        fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=.1)
        fig.savefig(run / "timing.svg", metadata={"Date": None},
                    bbox_inches="tight", pad_inches=.1)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Output directory from host.capture")
    print(plot_run(parser.parse_args().run))
