"""Record a serial connection or replay a file through the UART v1 decoder."""

import argparse
import csv
import json
import math
from collections.abc import Iterable
from pathlib import Path
from time import monotonic

import serial

from .decoder import Decoder, Rejection
from .timing import Timeline

FIELDS = ("offset", "boot_id", "seq", "t_us", "ax_m_s2", "ay_m_s2", "az_m_s2",
          "gx_rad_s", "gy_rad_s", "gz_rad_s", "event", "dt_us")


def serial_chunks(port, seconds: float):
    """An empty timed read does not end a connection."""
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        chunk = port.read(min(4096, port.in_waiting or 1))
        if chunk:
            yield chunk


def record(chunks: Iterable[bytes], output: Path, source: dict) -> dict:
    """Use a new directory, decoder and timing reference for every connection."""
    output.mkdir(parents=True, exist_ok=False)
    decoder = Decoder()
    timeline = Timeline()
    counts = dict(raw_bytes=0, frames=0, bad_header=0, bad_crc=0, incomplete=0,
                  eligible=0, excluded=0, missing_seq=0)
    summary = dict(source=source, protocol="UART v1", run_id=output.name,
                   counts=counts, complete=False)
    with (
        (output / "raw.bin").open("xb") as raw,
        (output / "samples.csv").open("x", newline="", encoding="utf-8") as samples,
        (output / "errors.csv").open("x", newline="", encoding="utf-8") as errors,
    ):
        rows = csv.writer(samples)
        rows.writerow(FIELDS)
        failures = csv.writer(errors)
        failures.writerow(("offset", "reason"))

        def reject(error):
            failures.writerow((error.offset, error.reason))
            counts[error.reason] += 1

        try:
            for chunk in chunks:
                raw.write(chunk)
                raw.flush()
                counts["raw_bytes"] += len(chunk)
                for item in decoder.feed(chunk):
                    if isinstance(item, Rejection):
                        reject(item)
                        continue
                    event, dt = timeline.observe(item)
                    if counts["frames"]:
                        counts["eligible" if dt is not None else "excluded"] += 1
                    axes = [f"{v / 1_000_000:.6f}" for v in item.axes]
                    rows.writerow((item.offset, item.boot_id, item.seq, item.t_us,
                                   *axes, event, dt))
                    counts["frames"] += 1
        except (OSError, KeyboardInterrupt) as error:
            summary["failure"] = type(error).__name__
            raise
        else:
            summary["complete"] = True
        finally:
            for error in decoder.finish():
                reject(error)
            samples.flush()
            errors.flush()
            counts["missing_seq"] = timeline.missing_seq
            (output / "summary.json").write_text(
                json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    inputs = cli.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--replay", type=Path, help="Raw UART byte stream")
    inputs.add_argument("--port", help="Explicit local serial device, 115200 8N1")
    cli.add_argument("--seconds", type=float, help="Host recording duration for --port")
    cli.add_argument("--synthetic", action="store_true", help="Label generated replay input")
    cli.add_argument("--out", required=True, type=Path, help="New run directory")
    args = cli.parse_args(argv)
    if args.out.exists():
        cli.error("Choose a new output directory to preserve earlier runs.")
    if args.replay is not None:
        if args.seconds is not None:
            cli.error("--seconds applies only to --port")
        source = dict(kind="synthetic replay" if args.synthetic else "file replay",
                      name=args.replay.name)
        with args.replay.open("rb") as stream:
            summary = record(iter(lambda: stream.read(4096), b""), args.out, source)
    else:
        if args.synthetic or not args.port:
            cli.error("Use a local port name for serial capture. --synthetic requires --replay.")
        if not args.seconds or not math.isfinite(args.seconds) or args.seconds <= 0:
            cli.error("--port requires a finite positive --seconds value")
        source = dict(kind="serial", name=args.port, baud=115200, framing="8N1",
                      requested_seconds=args.seconds)
        with serial.Serial(args.port, 115200, timeout=0.1) as port:
            summary = record(serial_chunks(port, args.seconds), args.out, source)
    print(json.dumps(summary["counts"]))


if __name__ == "__main__":
    main()
