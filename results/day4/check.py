"""Recalculate the three recorded Day 4 windows with the standard library."""

import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET_MS = 1000 / 52

# One-based first complete line of each new stream. See README for exclusions.
FIRST_LINE = {"still": 1, "flipped": 9, "rotation": 15}


def window(name, first_line):
    lines = (HERE / f"{name}.raw").read_bytes().splitlines()
    rows = []
    for line in lines[first_line - 1:]:
        seq, ts, ax, ay, az, gx, gy, gz, errors = line.split(b",")
        axes = tuple(map(float, (ax, ay, az, gx, gy, gz)))
        if not all(map(math.isfinite, axes)):
            raise ValueError(f"{name}: non-finite reading")
        rows.append((int(seq), int(ts), axes, int(errors)))

    start = rows[0][1] + 1_000_000
    stop = start + 10_000_000
    if any(b[1] <= a[1] for a, b in zip(rows, rows[1:])) or rows[-1][1] < stop:
        raise ValueError(f"{name}: non-monotonic timestamps or incomplete window")
    return [r for r in rows if start <= r[1] < stop]


def report(name, samples):
    dt = [(b[1] - a[1]) / 1000 for a, b in zip(samples, samples[1:])
          if b[0] == a[0] + 1]
    excluded = len(samples) - 1 - len(dt)
    if not dt:
        raise ValueError(f"{name}: no consecutive samples")
    errors = sorted(abs(t - TARGET_MS) for t in dt)
    p95 = errors[math.ceil(0.95 * len(errors)) - 1]
    axes = [r[2] for r in samples]
    mean_a = [statistics.mean(x) for x in zip(*(v[:3] for v in axes))]
    gyro_rms = [math.sqrt(statistics.mean(g * g for g in x))
                for x in zip(*(v[3:] for v in axes))]
    print(f"{name}: seq {samples[0][0]}..{samples[-1][0]}, {len(samples)} rows")
    print(f"  pairs {len(dt)}, excluded {excluded}, "
          f"read_errors {samples[0][3]}..{samples[-1][3]}")
    print(f"  mean dt {statistics.mean(dt):.6f} ms, "
          f"rate {1000 / statistics.mean(dt):.4f} Hz, "
          f"P95 / max absolute error {p95:.6f} / {errors[-1]:.6f} ms, "
          f"dt > 2T: {sum(t > 2 * TARGET_MS for t in dt)}")
    print("  mean acceleration (m/s^2)", *(round(v, 6) for v in mean_a))
    print("  mean |a| (m/s^2)", statistics.mean(math.hypot(*v[:3]) for v in axes))
    print("  mean |gyro| (rad/s)", statistics.mean(math.hypot(*v[3:]) for v in axes))
    print("  gyro RMS (rad/s)", *(round(v, 6) for v in gyro_rms))
    print("  gyro Z range (rad/s)", min(v[5] for v in axes), max(v[5] for v in axes))


if __name__ == "__main__":
    for label, first in FIRST_LINE.items():
        report(label, window(label, first))
