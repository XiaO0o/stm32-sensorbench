"""Show the interval distribution alongside delivery over MCU time."""

from collections import Counter

import numpy as np
from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from .compare import sample_rows
from .compare_plot import save
from .plot import BLUE, GRID, INK, ORANGE


@rc_context({"font.family": "DejaVu Serif", "svg.hashsalt": "sensorbench-stability"})
def draw_stability(root, runs, bins, output):
    """Each row is a separate run. Keep intervals at their recorded resolution."""
    fig = Figure(figsize=(8.2, 1.6 * len(runs) + .8))
    axes = fig.subplots(len(runs), 2, width_ratios=[1, 1.45], squeeze=False)
    for (left, right), run in zip(axes, runs):
        hz, name = run["nominal_hz"], run["run_id"]
        for ax in (left, right):
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_axisbelow(True)
            ax.tick_params(length=3, labelsize=8, colors=INK)
            ax.grid(axis="y", color=GRID, lw=.6)

        histogram = Counter(int(s["dt_us"]) for s in sample_rows(root / name) if s["dt_us"])
        ms = np.array(sorted(histogram)) / 1000
        share = [100 * histogram[t] / run["eligible"] for t in sorted(histogram)]
        target = 1000 / hz
        pad = .16 * max(.5, np.ptp(np.append(ms, target)))
        left.set_xlim(min(ms.min(), target) - pad, max(ms.max(), target) + pad)
        left.set_ylim(0, 110)
        left.set_yticks([0, 50, 100], ["0%", "50%", "100%"])
        if len(ms) <= 4 and np.all(np.diff(ms) > 1.6 * pad):
            left.set_xticks(ms, [f"{x:g}" for x in ms])
            for x, y in zip(ms, share):
                left.annotate(f"{y:.1f}%", (x, y), ha="center", color=BLUE,
                              xytext=(0, 6 if y < 88 else -15), textcoords="offset points",
                              fontsize=8, backgroundcolor="white")
        else:
            left.xaxis.set_major_locator(MaxNLocator(nbins=5))
        left.vlines(ms, 0, share, lw=2, color=BLUE)
        left.scatter(ms, share, s=20, color=BLUE, clip_on=False, zorder=3)
        left.axvline(target, ls="--", color=ORANGE, lw=1.2)
        left.set_title(f"{hz} Hz", loc="left", fontsize=10, weight="bold", color=INK)
        left.set_title(f"T = {target:.3f} ms", loc="right", fontsize=9, color=ORANGE)

        series = [b for b in bins if b["run_id"] == name]
        minutes = [(b["start_s"] + b["end_s"]) / 120 for b in series]
        counts = [b["delivered"] for b in series]
        right.scatter(minutes, counts, s=min(9, 700 / len(counts)), color=BLUE,
                      linewidths=0, clip_on=False)
        limit = run["measured_s"] / 60
        right.set_xticks(np.linspace(0, limit, 6 if limit == 10 else 7))
        right.set_xlim(0, limit)
        margin = max(.35, .1 * np.ptp(counts))
        right.set_ylim(min(counts) - margin, max(counts) + margin)
        right.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
        right.ticklabel_format(axis="y", useOffset=False)
        right.set_title(f"{run['delivered']:,} unique samples", loc="left",
                        fontsize=9, weight="bold", color=INK)
        right.set_title(f"{run['delivered_hz']:.3f} Hz", loc="right", fontsize=9, color=BLUE)

    for ax, title in zip(axes[0], ("(a)  Share of eligible intervals", "(b)  Unique samples per 10 s")):
        ax.text(0, 1.4, title, transform=ax.transAxes, fontsize=11, color=INK, weight="bold")
    axes[-1, 0].set_xlabel("Acquisition interval (ms)", fontsize=9)
    axes[-1, 1].set_xlabel("Elapsed measurement time (min)", fontsize=9)
    fig.subplots_adjust(left=.09, right=.98, top=1 - .62 / fig.get_figheight(),
                        bottom=.5 / fig.get_figheight(), hspace=.84, wspace=.35)
    save(fig, output, "stability")
