"""Verify the two recorded B runs and plot serial and debugger evidence separately."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from matplotlib import rc_context
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent


def check_replay(run, stress):
    source = HERE / ("stress" if stress else "normal")
    for line in (source / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((run / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name} differs from the recorded run")
    info = json.loads((run / "summary.json").read_text())
    original = json.loads((source / "summary.json").read_text())
    if not info["complete"] or info["counts"] != original["counts"]:
        raise ValueError("Replay incomplete or counts changed")

    with (run / "samples.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    seq = [int(row["seq"]) for row in rows]
    times = [int(row["t_us"]) for row in rows]
    if len({row["boot_id"] for row in rows}) != 1 or times[-1] - times[0] < 10_000_000:
        raise ValueError("Expected at least ten seconds in one boot")
    # Only the stress recording starts and ends on complete groups of four.
    expected = [n for n in range(seq[0], seq[-1] + 1) if not stress or n % 8 < 4]
    if seq != expected or (stress and (seq[0] % 8 != 0 or seq[-1] % 8 != 3)):
        raise ValueError("Unexpected retention order")
    gaps = 0
    for i in range(1, len(rows)):
        dt = times[i] - times[i - 1]
        consecutive = seq[i] == seq[i - 1] + 1
        if dt <= 0 or rows[i]["dt_us"] != (str(dt) if consecutive else ""):
            raise ValueError(f"Invalid interval at sequence {seq[i]}")
        gaps += not consecutive
    counts = info["counts"]
    if (counts["excluded"], counts["missing_seq"]) != (gaps, 4 * gaps):
        raise ValueError("Gap accounting mismatch")
    print(f"{source.name}: {len(seq)} frames, {gaps} gaps, {4 * gaps} missing numbers")
    if not stress:
        ms = np.diff(times) / 1000
        error = abs(ms - 1000 / 52)
        print(f"Mean {ms.mean():.6f} ms, {1000 / ms.mean():.6f} Hz, "
              f"pauses above 2T: {sum(ms > 2000 / 52)}")
        print("Absolute error P95 and max (ms):", np.percentile(error, [95, 100], method="linear"))
    return np.array(seq) - seq[0]


def check_snapshot(stress):
    # Addresses and reference words belong only to the two recorded ELFs.
    source = HERE / ("stress" if stress else "normal")
    base, reference = (0x20000398, 0x08005854) if stress else (0x20000388, 0x0800582C)
    words = {}
    for line in (source / "post-capture.txt").read_text().splitlines():
        if line.startswith("0x"):
            address, _, *values = line.split()
            for i, word in enumerate(values):
                words[int(address, 16) + 4 * i] = int(word, 16)
    if [words[a] for a in range(0x20000008, 0x20000018, 4)] != [
        0x420C0800, reference, 0x20000014, 0x8C
    ]:
        raise ValueError("RAM reference differs from recorded ELF")
    (init, _, reads, errors, conversions, sent, timeouts, _, _,
     accepted, dropped, peak) = [words[a] for a in range(base, base + 48, 4)]
    depth = words[0x200000AC]
    if any((init, errors, conversions, timeouts)) or (words[0x20000094], words[0x20000098]) != (48, 4):
        raise ValueError("Unexpected errors or queue configuration")
    batches, remainder = divmod(reads, 8)
    expected = 4 * batches + min(remainder, 4) if stress else reads
    if accepted != expected or reads != accepted + dropped:
        raise ValueError("Queue counters do not match the recorded mode")
    if not 0 <= depth <= peak <= 4 or accepted != sent + depth or (stress and peak != 4):
        raise ValueError("Expected a settled snapshot with no send in flight")
    print(f"Boot: {reads} reads, {accepted} accepted, {dropped} dropped, "
          f"{sent} sent, {depth} buffered, peak {peak}")
    return accepted, dropped


def draw(root, runs):
    blue, orange = "#00669B", "#B34705"
    fig = Figure(figsize=(7.2, 3.55))
    trace, counts = fig.subplots(2, 1)
    fig.subplots_adjust(left=.15, right=.98, top=.91, bottom=.06, hspace=1.05)
    for ax in (trace, counts):
        ax.set_yticks([1, 0], ["Normal", "Overload"])
        ax.set_ylim(-.5, 1.5)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=9, pad=6)
    trace.set_title("(a)  First 32 sequence positions", loc="left", weight="bold", fontsize=11)
    trace.set_xlim(-.6, 31.6)
    trace.set_xticks([0, 4, 8, 12, 16, 20, 24, 28, 31])
    trace.set_xlabel("Sequence offset from first received frame", fontsize=9)
    for boundary in (7.5, 15.5, 23.5):
        trace.axvline(boundary, color="#B3C0C9", lw=.8, ls="--")
    counts.set_title("(b)  Queue counters since boot", loc="left", weight="bold", fontsize=11)
    counts.set_xlim(0, 1)
    counts.set_xticks([])
    for y, (offsets, (accepted, dropped)) in zip((1, 0), runs):
        x = np.arange(32)
        present = np.isin(x, offsets)
        for mask, marker, color, label in [(present, "o", blue, "Received"),
                                           (~present, "x", orange, "Missing")]:
            trace.scatter(x[mask], np.full(mask.sum(), y), s=26, marker=marker,
                          color=color, label=label if y == 0 else None)
        left = 0
        for n, color, label in [(accepted, blue, "accepted"), (dropped, orange, "dropped")]:
            if n:
                width = n / (accepted + dropped)
                counts.barh(y, width, left=left, height=.7, color=color)
                counts.text(left + width / 2, y, f"{n:,} {label}", ha="center", va="center",
                            color="white", fontsize=9, weight="bold")
                left += width
    trace.legend(loc="lower right", bbox_to_anchor=(1, 1), ncol=2, frameon=False,
                 handletextpad=.3, columnspacing=1, borderaxespad=0, fontsize=9)
    fig.savefig(root / "queue.png", dpi=300, bbox_inches="tight", pad_inches=.1)
    fig.savefig(root / "queue.svg", metadata={"Date": None}, bbox_inches="tight")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Directory containing normal and stress replays")
    root = parser.parse_args().root
    normal = check_replay(root / "normal", False), check_snapshot(False)
    overload = check_replay(root / "stress", True), check_snapshot(True)
    with rc_context({"font.family": "DejaVu Serif", "svg.hashsalt": "sensorbench-day8"}):
        draw(root, (normal, overload))
