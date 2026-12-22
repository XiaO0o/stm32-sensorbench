"""Record one timed IMU trial or replay its immutable serial traces."""

import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import serial

from .benchmark import LOADS, STABILITY, profile, replay, require
from .control import STATUS, STOP, Client
from .decoder import Frame


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_info(image, variant, stability=False):
    root = Path(__file__).resolve().parents[1] / "firmware" / "imu_stream"
    inputs = [root / name for name in ("CMakeLists.txt", "Kconfig", "app.overlay",
                                       "prj.conf", "control.conf", "benchmark.conf")]
    inputs.extend(sorted((root / "src").glob("*.[ch]")))
    if variant == "B":
        inputs.append(root / "queued.conf")
    if stability:
        inputs.append(root / "stability.conf")
    config = image.with_name(".config")
    lines = config.read_text().splitlines()
    require('CONFIG_BOARD="b_u585i_iot02a"' in lines and
            "CONFIG_SENSORBENCH_BENCHMARK=y" in lines and
            ("CONFIG_SENSORBENCH_STABILITY=y" in lines) == stability and
            "CONFIG_SENSORBENCH_QUEUE_STRESS=y" not in lines and
            ("CONFIG_SENSORBENCH_QUEUED=y" in lines) == (variant == "B"),
            "wrong build configuration")
    return dict(image_sha256=digest(image), config_sha256=digest(config),
                inputs={str(p.relative_to(root)): digest(p) for p in inputs})


def capture(port, out, variant, load, stability_hz=None):
    opcode, hz, seconds = profile(variant, load, stability_hz)
    with (serial.Serial(port, 115200, timeout=0.05, write_timeout=1) as link,
          (out / "rx.bin").open("xb") as rx, (out / "tx.bin").open("xb") as tx):
        client = Client(link, rx, tx, benchmark=True)
        ready = client.command(STATUS)
        print("Initial", ready, flush=True)
        require(ready.queued == (variant == "B") and not ready.result, "wrong build")
        require(not ready.running, "board already running")
        try:
            started = client.command(opcode)
            require(started.result == 0 and started.running,
                    f"benchmark command rejected: result={started.result}")
            require(started.boot_id == ready.boot_id, "reset at start")
            # The board owns the window. Keep a longer guard for clock drift on long runs.
            guard = 3 if stability_hz else 1
            first_us = None
            next_log = 60
            for record in client.records(5 + seconds + guard):
                if not isinstance(record, Frame):
                    continue
                require(record.boot_id == ready.boot_id, "reset during capture")
                if first_us is None:
                    first_us = record.t_us
                elapsed = (record.t_us - first_us) // 1_000_000
                if stability_hz and elapsed >= next_log:
                    print(f"{hz} Hz: {elapsed} s since first sample, seq={record.seq}", flush=True)
                    next_log += 60
        finally:
            stopped = client.command(STOP, timeout=2.0)
            print("Stopped", stopped, flush=True)
        final = client.command(STATUS)
        require(not final.running and final.boot_id == ready.boot_id, "reset or failed STOP")


def recorded_profile(meta):
    """Reject inconsistent metadata before decoding the recorded command and footer."""
    stability_hz = meta.get("stability_hz")
    _, hz, seconds = profile(meta["variant"], meta["load"], stability_hz)
    require((meta["nominal_hz"], meta["warmup_s"], meta["measured_s"]) == (hz, 5, seconds),
            "inconsistent recording profile")
    return stability_hz


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--port")
    mode.add_argument("--replay", type=Path)
    cli.add_argument("--variant", choices=("A", "B"))
    cli.add_argument("--load", choices=LOADS)
    cli.add_argument("--image", type=Path)
    cli.add_argument("--order", type=int)
    cli.add_argument("--stability-hz", type=int, choices=STABILITY,
                     help="B normal only. Measure 26 or 104 Hz for 600 s, or 52 Hz for 1800 s.")
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    if args.replay:
        if args.stability_hz is not None:
            cli.error("replay takes the rate from run.json")
        meta = json.loads((args.replay / "run.json").read_text())
        require(meta["complete"], "source run was incomplete")
        stability_hz = recorded_profile(meta)
        for name in ("rx.bin", "tx.bin"):
            require(digest(args.replay / name) == meta["traces"][name], "modified trace")
        args.out.mkdir(parents=True, exist_ok=False)
        result = replay(args.replay, args.out, meta["variant"], meta["load"], stability_hz)
    else:
        if not (args.port and args.image and args.variant and args.load and args.order
                and args.order > 0):
            cli.error("live mode needs --port --variant --load --order --image")
        _, hz, seconds = profile(args.variant, args.load, args.stability_hz)
        meta = dict(run_id=args.out.name, order=args.order, variant=args.variant, load=args.load,
                    started_utc=datetime.now(timezone.utc).isoformat(), complete=False,
                    board="b_u585i_iot02a", imu="ISM330DHCX", nominal_hz=hz,
                    warmup_s=5, measured_s=seconds, uart="115200 8N1", host=platform.system(),
                    python=platform.python_version(), pyserial=serial.VERSION,
                    build=build_info(args.image, args.variant, args.stability_hz is not None))
        if args.stability_hz is not None:
            meta.update(stability_hz=hz, accel_range_g=4, gyro_range_dps=500,
                        axes="native sensor XYZ", timebase="MCU microseconds since boot",
                        timestamp="after fresh six-axis fetch", guard_s=3)
        args.out.mkdir(parents=True, exist_ok=False)
        path = args.out / "run.json"
        path.write_text(json.dumps(meta, indent=2) + "\n")
        try:
            capture(args.port, args.out, args.variant, args.load, args.stability_hz)
            result = replay(args.out, args.out, args.variant, args.load, args.stability_hz)
            meta["traces"] = {n: digest(args.out / n) for n in ("rx.bin", "tx.bin")}
            meta["complete"] = True
        except (Exception, KeyboardInterrupt) as exc:
            meta["failure"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            path.write_text(json.dumps(meta, indent=2) + "\n")
    print(meta["run_id"], result["metrics"], result["counters"],
          "injections", len(result["injections"]), "peak", result["peak_depth"],
          "CRC errors", result["session_bad_crc"])


if __name__ == "__main__":
    main()
