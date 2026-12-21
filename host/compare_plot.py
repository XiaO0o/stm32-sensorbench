"""Plot per-run timing metrics and acquisition intervals around sender waits."""

import csv
import gzip
import json
from collections import Counter

import numpy as np
from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from .benchmark import PERIOD_MS
from .plot import BLUE, GRID, INK, ORANGE


def save(fig, output, stem):
    fig.savefig(output / f"{stem}.png", dpi=300, bbox_inches="tight")
    svg = output / f"{stem}.svg"
    fig.savefig(svg, bbox_inches="tight", metadata={"Date": None})
    # Matplotlib leaves trailing spaces in multiline SVG paths.
    lines = svg.read_text(encoding="utf-8").splitlines()
    svg.write_text("".join(line.rstrip() + "\n" for line in lines), encoding="utf-8")


@rc_context({"font.family": "DejaVu Serif", "svg.hashsalt": "sensorbench-day10"})
def draw_comparison(rows, medians, output):
    """Three vertically separated marks show individual runs even when tied."""
    fig = Figure(figsize=(8.4, 4.7))
    axes = fig.subplots(2, 2)
    fig.subplots_adjust(left=.14, right=.91, top=.92, bottom=.10, hspace=.56, wspace=.85)
    panels = [
        ("p95_ms", "(a)  P95 absolute error (ms)", ".3f"),
        ("max_ms", "(b)  Maximum absolute error (ms)", ".3f"),
        ("pauses", "(c)  Intervals above 2T per run", "d"),
        ("acquired_hz", "(d)  Acquisition rate (Hz)", ".3f"),
    ]
    for ax, (key, title, fmt) in zip(axes.flat, panels):
        ax.set_title(title, loc="left", fontsize=10, color=INK, weight="bold", pad=10)
        ax.spines[:].set_visible(False)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4, integer=key == "pauses"))
        ax.tick_params(length=0, labelsize=8, pad=5, colors=INK)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=GRID, lw=.6)
        ax.axhline(1.5, color=GRID, lw=.8)
        ax.set_ylim(3.55, -.55)
        ax.set_yticks(range(4), [f"{r['variant']}   {r['load']}" for r in medians])
        values = [r[key] for r in rows]
        left = min(values) if key == "acquired_hz" else 0
        margin = .10 * max(max(values) - left, .1)
        ax.set_xlim(left - margin, max(values) + margin)
        for i, r in enumerate(medians):
            xs = [run[key] for run in rows
                  if run["variant"] == r["variant"] and run["load"] == r["load"]]
            color, marker = (ORANGE, "o") if r["variant"] == "A" else (BLUE, "s")
            ax.scatter(xs, [i - .20, i, i + .20], color=color, marker=marker, s=16, zorder=3)
            ax.text(1.04, i, format(r[key], fmt), transform=ax.get_yaxis_transform(),
                    color=color, va="center", fontsize=9, weight="bold")
    save(fig, output, "comparison")


def event_windows(run):
    """Align on the triggering sequence. Never bridge an ineligible interval."""
    path = run / "samples.csv"
    with (path.open(encoding="utf-8", newline="") if path.exists() else
          gzip.open(run / "samples.csv.gz", "rt", encoding="utf-8", newline="")) as f:
        rows = list(csv.DictReader(f))
    seqs = [int(r["seq"]) for r in rows]
    counts = Counter(seqs)
    index = {s: i for i, s in enumerate(seqs) if counts[s] == 1}
    events = json.loads((run / "summary.json").read_text())["injections"]
    windows = []
    for event in events:
        i = index.get(event["seq"])
        if i is None or i < 4 or i + 5 >= len(rows):
            continue
        window = rows[i - 3:i + 6]
        if all(r["dt_us"] for r in window):
            windows.append([int(r["dt_us"]) / 1000 for r in window])
    return np.array(windows).reshape(-1, 9), len(events)


@rc_context({"font.family": "DejaVu Serif", "svg.hashsalt": "sensorbench-day10"})
def draw_events(root, rows, output):
    """Each dot represents one complete neighborhood. Lines show pointwise medians."""
    builds = sorted({r["variant"] for r in rows})
    fig = Figure(figsize=(7.4, 1.98 * len(builds) + 0.95))
    axes = fig.subplots(len(builds), 1, sharex=True, sharey=True, squeeze=False)[:, 0]
    x = np.arange(-3, 6)
    highest = PERIOD_MS * 2
    for ax, variant in zip(axes, builds):
        selected = [r for r in rows if r["variant"] == variant and r["load"] == "delayed"]
        traces = [event_windows(root / r["run_id"]) for r in selected]
        values = np.concatenate([w for w, _ in traces])
        total = sum(n for _, n in traces)
        color = ORANGE if variant == "A" else BLUE
        style = "Synchronous" if variant == "A" else "Queued"
        ax.set_title(f"{variant}    {style} transmission", loc="left", weight="bold", fontsize=11)
        ax.set_title(f"{len(values)} / {total} complete windows", loc="right", fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, lw=.5)
        ax.axvspan(0, 1, color="#EDF0F3", lw=0)
        for k, label in [(1, "T"), (2, "2T")]:
            ax.axhline(k * PERIOD_MS, lw=.85, ls="--", color="#647889")
            ax.text(1.012, k * PERIOD_MS, label, transform=ax.get_yaxis_transform(),
                    fontsize=9, va="center", color=INK)
        if len(values):
            highest = max(highest, values.max())
            offsets = np.linspace(-.09, .09, len(values)) if len(values) > 1 else [0]
            ax.scatter(x + np.asarray(offsets)[:, None], values, s=7, color=color, alpha=.22,
                       linewidths=0, zorder=2)
            profile = np.median(values, axis=0)
            ax.plot(x, profile, lw=1.5, color=color, marker="o", markersize=4, zorder=3)
            ax.annotate(f"{profile[4]:.2f} ms", (1, profile[4]), xytext=(10, 6),
                        textcoords="offset points", color=color, weight="bold", fontsize=9)
        ax.set_ylabel("Interval (ms)", fontsize=9)
        ax.tick_params(labelsize=9)
    axes[-1].set_xticks(x, [str(i) if i <= 0 else f"+{i}" for i in x])
    axes[-1].set_xlabel("Interval ending at sample offset from the trigger frame", fontsize=10)
    axes[-1].set_xlim(-3.35, 5.35)
    axes[-1].set_ylim(0, highest * 1.21)
    fig.subplots_adjust(left=.10, right=.94, bottom=.52 / fig.get_figheight(),
                        top=1 - .34 / fig.get_figheight(), hspace=.50)
    save(fig, output, "events")
