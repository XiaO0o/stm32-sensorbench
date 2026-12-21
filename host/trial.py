"""Record one 52 Hz hardware trial or replay its immutable serial traces."""

import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import serial

from .benchmark import LOADS, replay, require
from .control import STATUS, STOP, Client


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_info(image, variant):
    root = Path(__file__).resolve().parents[1] / "firmware" / "imu_stream"
    inputs = [root / name for name in ("CMakeLists.txt", "Kconfig", "app.overlay",
                                       "prj.conf", "control.conf", "benchmark.conf")]
    inputs.extend(sorted((root / "src").glob("*.[ch]")))
    if variant == "B":
        inputs.append(root / "queued.conf")
    config = image.with_name(".config")
    lines = config.read_text().splitlines()
    require('CONFIG_BOARD="b_u585i_iot02a"' in lines and
            "CONFIG_SENSORBENCH_BENCHMARK=y" in lines and
            "CONFIG_SENSORBENCH_QUEUE_STRESS=y" not in lines and
            ("CONFIG_SENSORBENCH_QUEUED=y" in lines) == (variant == "B"),
            "wrong build configuration")
    return dict(image_sha256=digest(image), config_sha256=digest(config),
                inputs={str(p.relative_to(root)): digest(p) for p in inputs})


def capture(port, out, variant, load):
    with (serial.Serial(port, 115200, timeout=0.05, write_timeout=1) as link,
          (out / "rx.bin").open("xb") as rx, (out / "tx.bin").open("xb") as tx):
        client = Client(link, rx, tx, benchmark=True)
        ready = client.command(STATUS)
        print("Initial", ready, flush=True)
        require(ready.queued == (variant == "B") and not ready.result, "wrong build")
        require(not ready.running, "board already running")
        try:
            started = client.command(LOADS[load])
            require(started.result == 0 and started.running, "benchmark command rejected")
            require(started.boot_id == ready.boot_id, "reset at start")
            # The board owns the window. Allow a guard interval before stopping.
            client.listen(66.0)
        finally:
            stopped = client.command(STOP, timeout=2.0)
            print("Stopped", stopped, flush=True)
        final = client.command(STATUS)
        require(not final.running and final.boot_id == ready.boot_id, "reset or failed STOP")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--port")
    mode.add_argument("--replay", type=Path)
    cli.add_argument("--variant", choices=("A", "B"))
    cli.add_argument("--load", choices=LOADS)
    cli.add_argument("--image", type=Path)
    cli.add_argument("--order", type=int)
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    if args.replay:
        meta = json.loads((args.replay / "run.json").read_text())
        require(meta["complete"], "source run was incomplete")
        for name in ("rx.bin", "tx.bin"):
            require(digest(args.replay / name) == meta["traces"][name], "modified trace")
        args.out.mkdir(parents=True, exist_ok=False)
        result = replay(args.replay, args.out, meta["variant"], meta["load"])
    else:
        if not (args.port and args.image and args.variant and args.load and args.order
                and args.order > 0):
            cli.error("live mode needs --port --variant --load --order --image")
        meta = dict(run_id=args.out.name, order=args.order, variant=args.variant, load=args.load,
                    started_utc=datetime.now(timezone.utc).isoformat(), complete=False,
                    board="b_u585i_iot02a", imu="ISM330DHCX", nominal_hz=52,
                    warmup_s=5, measured_s=60, uart="115200 8N1", host=platform.system(),
                    python=platform.python_version(), pyserial=serial.VERSION,
                    build=build_info(args.image, args.variant))
        args.out.mkdir(parents=True, exist_ok=False)
        path = args.out / "run.json"
        path.write_text(json.dumps(meta, indent=2) + "\n")
        try:
            capture(args.port, args.out, args.variant, args.load)
            result = replay(args.out, args.out, args.variant, args.load)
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
