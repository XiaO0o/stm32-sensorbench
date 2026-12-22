"""Validate a captured experiment and compute timing from MCU timestamps only."""

import csv
import json
from dataclasses import asdict
from struct import Struct

import numpy as np

from .capture import FIELDS
from .control import STATUS, STOP, request
from .decoder import FRAME_SIZE, Decoder, Frame, Rejection, Reply, Telemetry
from .timing import Timeline

LOADS = {"normal": 4, "delayed": 5}
# Nominal Hz -> (start opcode, measured seconds, CTRL1_XL, CTRL2_G).
STABILITY = {
    26: (6, 600, 0x28, 0x24),
    104: (7, 600, 0x48, 0x44),
    52: (8, 1800, 0x38, 0x34),
}
SUMMARY = Struct("<IIQ6I")
EVENT = Struct("<4IQQQ")
PERIOD_MS = 1000 / 52
MASK = 0xFFFFFFFF
COUNTERS = ("reads", "sent", "dropped", "read_errors", "conversion_errors", "tx_timeouts")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def profile(variant, load, stability_hz):
    """Return the start opcode, nominal rate and measured seconds."""
    if stability_hz is None:
        return LOADS[load], 52, 60
    require(variant == "B" and load == "normal" and stability_hz in STABILITY,
            "invalid stability profile")
    opcode, seconds, _, _ = STABILITY[stability_hz]
    return opcode, stability_hz, seconds


def exchange(rx, tx, variant, opcode):
    """Separate the four replies, the data region and the post-drain reports."""
    rid = int.from_bytes(tx[6:10], "little")
    ops = (STATUS, opcode, STOP, STATUS)
    ids = [(rid + i) & MASK for i in range(4)]
    require(tx == b"".join(request(i, op) for i, op in zip(ids, ops)), "invalid TX trace")
    decoder = Decoder(benchmark=True)
    records = decoder.feed(rx) + decoder.finish()
    first = next((i for i, r in enumerate(records) if isinstance(r, Reply)
                  and (r.request_id, r.opcode) == (rid, STATUS)), None)
    require(first is not None, "missing initial STATUS")
    records = records[first:]
    replies = [r for r in records if isinstance(r, Reply)]
    require(len(replies) == 4 and records[:2] == replies[:2] and records[-2:] == replies[-2:],
            "incomplete command exchange")
    boot = replies[0].boot_id
    for r, i, op, running in zip(replies, ids, ops, (0, 1, 0, 0)):
        require(r.boot_id == boot, "MCU reset")
        require((r.request_id, r.opcode, r.result, r.running, r.queued)
                == (i, op, 0, running, int(variant == "B")), "wrong reply or build")
    for a, b in ((replies[0], replies[1]), (replies[2], replies[3])):
        require(all(getattr(a, k) == getattr(b, k) for k in COUNTERS), "idle counter drift")
    reports = [r for r in records if isinstance(r, Telemetry)]
    report_start = len(records) - 2 - len(reports)
    require(len(reports) >= 2 and records[report_start:-2] == reports,
            "incomplete or interleaved report")
    require([r.kind for r in reports] == [4] + [5] * (len(reports) - 2) + [6],
            "invalid report order")
    for r in reports:
        require(r.payload[:8] == ids[1].to_bytes(4, "little") + boot.to_bytes(4, "little"),
                "stale report")
    require(replies[-1].offset + FRAME_SIZE == len(rx), "unexpected tail")
    require(replies[0].offset + FRAME_SIZE == replies[1].offset, "unexpected idle bytes")
    for left, right in zip(records[report_start:], records[report_start + 1:]):
        require(left.offset + FRAME_SIZE == right.offset, "damaged report or STOP")
    data = records[2:report_start]
    require(all(isinstance(r, (Frame, Rejection)) for r in data), "unexpected record")
    return replies, reports, data


def measure(samples, start, first_seq, counts, hz=52, seconds=60):
    """Keep long consecutive intervals. A gap breaks adjacency only at that gap."""
    timeline = Timeline()
    rows, dt, unique = [], [], set()
    for f in samples:
        if not start <= f.t_us < start + seconds * 1_000_000:
            continue
        require(((f.seq - first_seq) & MASK) < counts["reads"], "sequence outside window")
        event, interval = timeline.observe(f)
        require(event not in ("clock_discontinuity", "ambiguous"), "ambiguous time or sequence")
        if interval is not None:
            dt.append(interval)
        unique.add(f.seq)
        axes = [f"{value / 1_000_000:.6f}" for value in f.axes]
        rows.append((f.offset, f.boot_id, f.seq, f.t_us, *axes, event, interval))
    require(dt, "no eligible intervals")
    require(len(unique) <= counts["sent"] + counts["tx_timeouts"], "too many samples")
    intervals = np.asarray(dt) / 1000
    period_ms = 1000 / hz
    errors = np.abs(intervals - period_ms)
    metrics = dict(eligible=len(dt), excluded=len(rows) - 1 - len(dt),
                   p95_ms=float(np.percentile(errors, 95, method="linear")),
                   max_ms=float(errors.max()), pauses=int(np.sum(intervals > 2 * period_ms)),
                   acquired_hz=counts["reads"] / seconds, delivered_hz=len(unique) / seconds,
                   delivered=len(unique), missing_seq=timeline.missing_seq,
                   duplicates=len(rows) - len(unique))
    return metrics, rows


def analyze(rx, tx, variant, load, stability_hz=None):
    opcode, hz, seconds = profile(variant, load, stability_hz)
    replies, reports, data = exchange(rx, tx, variant, opcode)
    before, after = replies[1:3]
    _, boot, start, *values = SUMMARY.unpack(reports[0].payload)
    _, _, stop, first, peak, n, delay, cadence, duration = SUMMARY.unpack(reports[-1].payload)
    end_us = start + seconds * 1_000_000
    require(stop >= end_us and duration == end_us - start, "wrong measurement duration")
    if stability_hz is None:
        require(delay == (40 if load == "delayed" else 0) and cadence == 100, "wrong load")
    else:
        # Stability runs carry both sensor readbacks in the unused cadence word.
        rate, xl, g = Struct("<HBB").unpack_from(reports[-1].payload, 32)
        require(rate == hz and (xl & 0xFC, g) == STABILITY[hz][2:], "wrong IMU settings")
        require(delay == n == 0, "unexpected delay")
    require(peak <= after.peak_depth <= (4 if variant == "B" else 0), "invalid queue depth")
    counts = dict(zip(COUNTERS, values))
    total = {k: (getattr(after, k) - getattr(before, k)) & MASK for k in COUNTERS}
    for c in (total, counts):
        require(c["reads"] == c["sent"] + c["dropped"] + c["conversion_errors"]
                + c["tx_timeouts"], "unbalanced counters")
        require(variant == "B" or c["dropped"] == 0, "queue drop in A")
    require(all(counts[k] <= total[k] < 2**31 for k in COUNTERS), "counter mismatch")
    require(((first - before.reads) & MASK) + counts["reads"] <= total["reads"],
            "invalid first sequence")
    samples = [r for r in data if isinstance(r, Frame)]
    require(all(f.boot_id == boot for f in samples), "MCU reset in stream")
    errors = [asdict(r) for r in data if isinstance(r, Rejection)]
    require(samples and samples[0].t_us < start and samples[-1].t_us >= end_us,
            "missing warm-up or trailing guard")
    for f in samples:
        require(((f.seq - before.reads) & MASK) < total["reads"], "sequence outside run")
        inside = ((f.seq - first) & MASK) < counts["reads"]
        require(inside == (start <= f.t_us < end_us), "window mismatch")
    metrics, rows = measure(samples, start, first, counts, hz, seconds)
    require(n == len(reports) - 2 == (counts["sent"] // cadence if delay else 0),
            "injection count mismatch")
    events = []
    last = start
    for index, record in enumerate(reports[1:-1], 1):
        _, _, ordinal, seq, begin, end, reserved = EVENT.unpack(record.payload)
        require(ordinal == index * cadence and reserved == 0, "wrong injection cadence")
        require(last <= begin < end and ((seq - first) & MASK) < counts["reads"],
                "invalid injection event")
        if len(rows) == counts["sent"] == metrics["delivered"] and not counts["tx_timeouts"]:
            trigger = rows[ordinal - 1]
            require(trigger[2] == seq and trigger[3] <= begin, "wrong injection trigger")
        events.append(dict(ordinal=ordinal, seq=seq, before_us=begin, after_us=end))
        last = end
    data_bytes = reports[0].offset - before.offset - FRAME_SIZE
    summary = dict(variant=variant, load=load, boot_id=boot, start_us=start,
                   end_us=end_us, stop_request_us=stop, first_seq=first,
                   peak_depth=peak, counters=counts, session_deltas=total,
                   snapshots=[asdict(r) for r in replies], injections=events,
                   prefix_bytes=replies[0].offset, errors=errors,
                   session_unparsed_bytes=data_bytes - len(samples) * FRAME_SIZE,
                   session_bad_crc=sum(e["reason"] == "bad_crc" for e in errors),
                   metrics=metrics)
    if stability_hz is not None:
        anomalies = []
        for row in rows:
            event, dt = row[-2:]
            if event not in ("start", "next") or (dt is not None and dt * hz > 2_000_000):
                anomalies.append(dict(seq=row[2], t_us=row[3], elapsed_us=row[3] - start,
                                      event="pause" if event == "next" else event, dt_us=dt))
        summary.update(nominal_hz=hz, measured_s=seconds, resets=0,
                       ctrl1_xl=xl, ctrl2_g=g, anomalies=anomalies)
    return summary, rows


def replay(source, output, variant, load, stability_hz=None):
    result, rows = analyze((source / "rx.bin").read_bytes(), (source / "tx.bin").read_bytes(),
                           variant, load, stability_hz)
    with (output / "samples.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerows(rows)
    with (output / "summary.json").open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    return result
