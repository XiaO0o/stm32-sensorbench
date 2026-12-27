"""Draw the figures of the README from the archived runs.

    python docs/figures/draw.py        writes docs/figures/*.svg
"""

import csv
import gzip
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OUT = Path(__file__).resolve().parent
RESULTS = OUT.parents[1] / "results"
T = 1000 / 52  # nominal period in ms
INCH = 100  # pixels; GitHub shows the figures 846 pixels wide

STYLE = {
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 10, "axes.labelsize": 10.5,
    "xtick.labelsize": 9.5, "ytick.labelsize": 9.5, "legend.fontsize": 9.5,
    "axes.linewidth": .8, "lines.linewidth": 1.3, "patch.linewidth": .8,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.width": .8, "ytick.major.width": .8, "xtick.major.size": 3.5, "ytick.major.size": 3.5,
    "axes.grid": True, "grid.linewidth": .5, "axes.axisbelow": True,
    "legend.fancybox": False, "legend.framealpha": 1, "legend.borderpad": .35, "legend.handlelength": 1.9,
    "svg.fonttype": "path", "svg.hashsalt": "sensorbench-readme", "figure.dpi": INCH, "savefig.transparent": True,
}
THEMES = {
    "light": dict(ink="#000000", soft="#8a8a8a", grid="#d9d9d9", fill="#ececec", paper="#ffffff", blue="#33608c", red="#a8383b"),
    "dark": dict(ink="#e6edf3", soft="#8b949e", grid="#2f353d", fill="#262c34", paper="#0d1117", blue="#86b0dc", red="#e08a8a"),
}


def use(theme):
    c = THEMES[theme]
    plt.rcParams.update(STYLE)
    plt.rcParams.update({
        "text.color": c["ink"], "axes.labelcolor": c["ink"], "axes.edgecolor": c["ink"], "xtick.color": c["ink"],
        "ytick.color": c["ink"], "grid.color": c["grid"], "legend.edgecolor": c["soft"], "legend.facecolor": c["paper"],
        "axes.facecolor": "none",
    })
    return c


def place(fig, x, y, w, h, **more):
    """Axes at a place given in pixels from the top left corner."""
    width, height = fig.get_size_inches() * INCH
    return fig.add_axes([x / width, 1 - (y + h) / height, w / width, h / height], **more)


def below(fig, x, text):
    """The label of one part of the figure, centred on x."""
    width, height = fig.get_size_inches() * INCH
    fig.text(x / width, 8 / height, text, ha="center", va="baseline", fontsize=10.5)


def save(fig, name, theme):
    path = OUT / f"{name}-{theme}.svg"
    fig.savefig(path, metadata={"Date": None})
    path.write_text("".join(line.rstrip() + "\n" for line in path.read_text().splitlines()))
    plt.close(fig)


def fetch_times(run):
    """MCU timestamps of all samples of a run, in ms."""
    with gzip.open(RESULTS / run / "samples.csv.gz", "rt", newline="") as f:
        return np.array([int(r["t_us"]) for r in csv.DictReader(f)]) / 1000


def waits(run_id):
    with open(RESULTS / "day10" / "waits.csv", newline="") as f:
        return [(int(r["before_us"]) / 1000, int(r["after_us"]) / 1000) for r in csv.DictReader(f) if r["run_id"] == run_id]


# --- The two designs, and one pause in each ---

def designs(theme):
    c = use(theme)
    fig = plt.figure(figsize=(8.46, 2.72))
    ax = place(fig, 0, 0, 392, 240)
    ax.set(xlim=(0, 392), ylim=(240, 0))
    ax.axis("off")

    def box(x, y, w, text, h=30, color=None):
        ax.add_patch(Rectangle((x, y - h / 2), w, h, fc=c["paper"], ec=color or c["ink"], lw=1.3 if color else .9, zorder=3))
        ax.text(x + w / 2, y, text, ha="center", va="center", zorder=4, linespacing=1.1)

    def thread(x, y, w, text):
        ax.add_patch(Rectangle((x, y - 26), w, 52, fc=c["fill"], ec="none", zorder=1))
        ax.text(x + w / 2, y + 36, text, ha="center", va="center", fontsize=9.5, style="italic")

    def arrow(x0, x1, y):
        ax.annotate("", xy=(x1, y), xytext=(x0, y), zorder=5,
                    arrowprops=dict(arrowstyle="-|>", color=c["ink"], lw=.9, shrinkA=0, shrinkB=0, mutation_scale=8))

    for y, name in ((58, "A. Synchronous"), (174, "B. Queued")):
        ax.text(0, y - 40, name, va="center", fontweight="bold")
        box(1, y, 46, "IMU")
        box(345, y, 46, "Host")
    thread(76, 58, 236, "one thread")
    box(84, 58, 90, "fetch, stamp")
    box(222, 58, 82, "send", color=c["red"])
    for x0, x1 in ((47, 84), (174, 222), (304, 345)):
        arrow(x0, x1, 58)
    thread(70, 174, 100, "acquisition thread")
    box(76, 174, 88, "fetch, stamp")
    for i in range(4):
        ax.add_patch(Rectangle((191 + 12 * i, 164), 12, 20, fc=c["paper"], ec=c["ink"], lw=.9, zorder=3))
    ax.text(215, 210, "queue", ha="center", va="center", fontsize=9.5, style="italic")
    thread(262, 174, 62, "sender thread")
    box(268, 174, 50, "send", color=c["red"])
    for x0, x1 in ((47, 76), (164, 191), (239, 268), (318, 345)):
        arrow(x0, x1, 174)

    t = place(fig, 440, 14, 398, 184)
    t.set(xlim=(-46, 92), ylim=(-.62, 1.62), yticks=(0, 1), xlabel="time since the start of the pause (ms)")
    t.set_yticklabels(("B", "A"), fontweight="bold")
    t.tick_params(axis="y", length=0, pad=6)
    t.grid(axis="y", visible=False)
    for y, run in ((1, "02-a-delayed"), (0, "07-b-delayed")):
        before, after = waits(run)[3]
        times = fetch_times(f"day10/runs/{run}") - before
        near = times[(times > -70) & (times < 120)]
        t.barh(y, after - before, left=0, height=.34, color=c["fill"], ec=c["red"], lw=1.1, zorder=2)
        t.plot(near, np.full(len(near), y), "|", color=c["blue"], ms=17, mew=1.8, zorder=3)
        for p, q in zip(near, near[1:]):
            if -46 < (p + q) / 2 < 92 and p > -46 and q < 92:
                long = q - p > 2 * T
                t.text((p + q) / 2, y + .3, f"{q - p:.1f}", ha="center", va="center", fontsize=9.5,
                       color=c["red"] if long else c["ink"], fontweight="bold" if long else "normal")
    t.text(20, 1, "sender paused", ha="center", va="center", color=c["red"], zorder=4)
    t.text(-22, .66, "fetch", ha="center", va="center", color=c["blue"])
    below(fig, 196, "(a) The two designs")
    below(fig, 639, "(b) One pause, measured (intervals in ms)")
    save(fig, "designs", theme)


# --- Intervals and their errors ---

def dots(ax, x, y, color):
    """Round marks as one path of very short strokes: a tenth of the size of separate markers."""
    step = np.column_stack([x, x + 1e-3, np.full(len(x), np.nan)]).ravel()
    ax.plot(step, np.repeat(y, 3), color=color, lw=2.6, solid_capstyle="round", zorder=3)


def intervals(theme):
    c = use(theme)
    fig = plt.figure(figsize=(8.46, 3.2))
    for y, run, name, color in ((12, "02-a-delayed", "A, 40 ms pauses", c["red"]), (134, "07-b-delayed", "B, 40 ms pauses", c["blue"])):
        times = fetch_times(f"day10/runs/{run}")
        a = place(fig, 46, y, 432, 112)
        for k in (1, 2):
            a.axhline(k * T, color=c["ink"], lw=.9, ls=(0, (4, 3)), zorder=4)
            a.text(60.7, k * T, "$T$" if k == 1 else "$2T$", ha="left", va="center")
        dots(a, (times[1:] - times[0]) / 1000, np.diff(times), color)
        a.set(xlim=(0, 60), ylim=(0, 62), yticks=(0, 20, 40, 60), xticks=range(0, 61, 10))
        a.set_ylabel("$\\Delta t$ (ms)", labelpad=3)
        a.text(1, 53, name, ha="left", va="center")
        if y == 12:
            a.tick_params(labelbottom=False)
        else:
            a.set_xlabel("time (s)", labelpad=2)

    b = place(fig, 568, 12, 268, 234)
    for design, ids, color in (("A", dict(normal=("01", "04", "05"), delayed=("02", "03", "06")), c["red"]),
                               ("B", dict(normal=("08", "09", "12"), delayed=("07", "10", "11")), c["blue"])):
        for load, style, width in (("normal", (0, (4, 2)), 1.2), ("delayed", "-", 1.6)):
            runs = [f"day10/runs/{i}-{design.lower()}-{load}" for i in ids[load]]
            error = np.sort(np.concatenate([abs(np.diff(fetch_times(r)) - T) for r in runs]))
            above = 1 - np.arange(1, len(error) + 1) / len(error)
            x = np.concatenate([[.05], error])
            y = np.concatenate([[1], above])
            y[-1] = 1e-5  # the curve ends at the largest error
            b.step(x, y, where="post", color=color, ls=style, lw=width,
                   label=f"{design}, {'no pauses' if load == 'normal' else '40 ms pauses'}")
    b.set(xscale="log", yscale="log", xlim=(.1, 50), ylim=(1e-3, 1.4), xlabel="error $e = |\\Delta t - T|$ (ms)",
          ylabel="fraction of intervals with a larger error", xticks=(.1, 1, 10))
    b.set_xticklabels(("0.1", "1", "10"))
    b.set_yticks((1e-3, 1e-2, 1e-1, 1))
    b.set_yticklabels(("0.1%", "1%", "10%", "100%"))
    b.minorticks_off()
    b.legend(loc="upper right", labelspacing=.25, handlelength=1.6)
    below(fig, 262, "(a) Intervals over 60 s")
    below(fig, 702, "(b) Tail of the error")
    save(fig, "intervals", theme)


# --- Three rates, and 30 minutes at one of them ---

def rates(theme):
    c = use(theme)
    fig = plt.figure(figsize=(8.46, 2.62))
    runs = ((26, "01-b-26hz"), (52, "03-b-52hz"), (104, "02-b-104hz"))
    a = place(fig, 62, 12, 296, 180)
    for row, (hz, run) in enumerate(runs):
        period = 1000 / hz
        steps = np.diff(fetch_times(f"day11/runs/{run}"))
        values, counts = np.unique(np.round(steps, 3), return_counts=True)
        keep = counts > .001 * len(steps)
        base = 2 - row
        for v, n in zip(values[keep] / period, counts[keep] / len(steps)):
            a.plot([v, v], [base, base + .72 * n], color=c["blue"], lw=3, solid_capstyle="butt")
            right = v > steps.mean() / period
            a.text(v + (.003 if right else -.003), base + .72 * n, f"{100 * n:.0f}%", ha="left" if right else "right",
                   va="center" if n > .2 else "bottom", fontsize=9.5)
        a.axhline(base, color=c["ink"], lw=.6)
        a.plot([steps.mean() / period] * 2, [base, base + .86], color=c["red"], lw=1.1, ls=(0, (3, 2)))
        print(f"  {hz} Hz: mean interval {steps.mean() / period:.4f} T, values {values[keep]}")
    a.set(xlim=(.87, 1.08), ylim=(0, 3), yticks=(2.36, 1.36, .36), xlabel="interval $\\Delta t / T$")
    a.set_yticklabels(("26 Hz", "52 Hz", "104 Hz"))
    a.tick_params(axis="y", length=0)
    a.grid(axis="y", visible=False)
    a.plot([], [], color=c["blue"], lw=3, label="intervals")
    a.plot([], [], color=c["red"], lw=1.1, ls=(0, (3, 2)), label="mean, 0.941 $T$")
    a.legend(loc="upper right", labelspacing=.25, handlelength=1.6)

    b = place(fig, 440, 12, 396, 180)
    t = fetch_times("day11/runs/03-b-52hz")
    n = np.arange(len(t))
    deviation = t - np.polyval(np.polyfit(n, t, 1), n)
    minutes = (t - t[0]) / 60000
    edges = np.arange(0, 30.001, 1 / 12)  # one mark for each 5 s
    which = np.digitize(minutes, edges) - 1
    low = [deviation[which == k].min() for k in range(len(edges) - 1)]
    high = [deviation[which == k].max() for k in range(len(edges) - 1)]
    b.fill_between(edges[:-1] + 1 / 24, low, high, color=c["blue"], alpha=.55, lw=0, step="mid")
    b.axhline(0, color=c["ink"], lw=.8)
    b.set(xlim=(0, 30), ylim=(-2.2, 2.2), yticks=(-2, -1, 0, 1, 2), xlabel="time (min)", ylabel="deviation (ms)")
    print(f"  30 min: deviation {deviation.min():.3f} to {deviation.max():.3f} ms, rms {deviation.std():.3f} ms, {len(t)} samples")
    below(fig, 210, "(a) Intervals at three settings")
    below(fig, 638, "(b) Deviation from a constant rate over 30 min")
    save(fig, "rates", theme)


if __name__ == "__main__":
    for theme in THEMES:
        designs(theme)
        intervals(theme)
        rates(theme)
