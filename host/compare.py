"""Recheck complete 52 Hz trials from raw bytes and summarize per-run metrics."""

import argparse
import csv
import gzip
import json
from bisect import bisect_left
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from .benchmark import replay, require
from .trial import digest, recorded_profile

ORDER = ("normal", "delayed", "delayed", "normal", "normal", "delayed",
         "delayed", "normal", "normal", "delayed", "delayed", "normal")


def checked_run(folder, *, stability=False):
    """Recreate both outputs. Refuse a partial attempt or a modified recording."""
    meta = json.loads((folder / "run.json").read_text())
    require(meta["complete"] and meta["run_id"] == folder.name, f"invalid run {folder.name}")
    hz = recorded_profile(meta)
    require((hz is not None) == stability, "incompatible profile")
    for name in ("rx.bin", "tx.bin"):
        require(digest(folder / name) == meta["traces"][name], f"modified {folder.name}/{name}")
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        result = replay(folder, out, meta["variant"], meta["load"], hz)
        for name in ("samples.csv", "summary.json"):
            source = folder / name
            recorded = (gzip.decompress((folder / "samples.csv.gz").read_bytes())
                        if name == "samples.csv" and not source.exists() else source.read_bytes())
            require(recorded == (out / name).read_bytes(),
                    f"replay differs for {folder.name}/{name}")
    return meta, result


def sample_rows(folder):
    """Read a verified live CSV or its lossless archive."""
    path = folder / "samples.csv"
    with (path.open(encoding="utf-8", newline="") if path.exists() else
          gzip.open(folder / "samples.csv.gz", "rt", encoding="utf-8", newline="")) as stream:
        yield from csv.DictReader(stream)


def wait_evidence(folder, result):
    """Count distinct delivered samples stamped within each complete sender wait."""
    if not result["injections"]:
        return []
    samples = {int(r["seq"]): int(r["t_us"]) for r in sample_rows(folder)}
    times = sorted(samples.values())
    records = []
    for event in result["injections"]:
        left, right = event["before_us"], event["after_us"]
        count = bisect_left(times, right) - bisect_left(times, left)
        full = result["start_us"] <= left < right <= result["end_us"]
        records.append(dict(run_id=folder.name, variant=result["variant"], **event,
                            elapsed_us=right - left, full_window=full,
                            samples_during_wait=count if full else None))
    return records


def run_row(meta, result):
    return dict(order=meta["order"], run_id=meta["run_id"],
                variant=meta["variant"], load=meta["load"], boot_id=result["boot_id"],
                **result["metrics"], **result["counters"], peak_depth=result["peak_depth"],
                injections=len(result["injections"]), session_bad_crc=result["session_bad_crc"],
                session_unparsed_bytes=result["session_unparsed_bytes"])


def summarize(rows):
    """Keep runs equally weighted regardless of sample count."""
    require(len(rows) == 12, "expected twelve complete runs")
    rows = sorted(rows, key=lambda row: row["order"])
    for i, (row, load) in enumerate(zip(rows, ORDER), 1):
        require((row["order"], row["variant"], row["load"]) == (i, "A" if i <= 6 else "B", load),
                f"incorrect condition or order at run {i}")
    keys = [k for k in rows[0] if k not in ("order", "run_id", "variant", "load", "boot_id")]
    medians = []
    for variant in ("A", "B"):
        for load in ("normal", "delayed"):
            group = [r for r in rows if r["variant"] == variant and r["load"] == load]
            values = {k: median(r[k] for r in group) for k in keys}
            medians.append(dict(variant=variant, load=load, **values))
    return medians


def check_campaign(root):
    """Verify raw, derived and build evidence before combining the runs."""
    rows = []
    images = {}
    waits = []
    seen = set()
    for path in sorted(root.glob("*/run.json")):
        meta, result = checked_run(path.parent)
        trace = meta["traces"]["rx.bin"]
        require(trace not in seen, "duplicate recording")
        seen.add(trace)
        waits.extend(wait_evidence(path.parent, result))
        variant = meta["variant"]
        require(meta["board"] == "b_u585i_iot02a" and meta["imu"] == "ISM330DHCX"
                and meta["uart"] == "115200 8N1", "unexpected hardware profile")
        require(meta["build"] == images.setdefault(variant, meta["build"]),
                f"firmware changed within {variant}")
        rows.append(run_row(meta, result))
    require(len(rows) == 12, "expected twelve complete runs")
    a, b = (images[v]["inputs"].copy() for v in ("A", "B"))
    require(b.pop("queued.conf", None) is not None and a == b, "different common inputs")
    return sorted(rows, key=lambda r: r["order"]), waits


def write_rows(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runs", type=Path, help="Directory containing 12 accepted run directories")
    cli.add_argument("--out", type=Path, required=True, help="New destination")
    args = cli.parse_args()
    rows, waits = check_campaign(args.runs)
    medians = summarize(rows)
    args.out.mkdir(parents=True, exist_ok=False)
    write_rows(args.out / "runs.csv", rows)
    write_rows(args.out / "medians.csv", medians)
    if waits:
        write_rows(args.out / "waits.csv", waits)
    from .compare_plot import draw_comparison, draw_events
    draw_comparison(rows, medians, args.out)
    draw_events(args.runs, rows, args.out)
    print(f"Replayed {len(rows)} trials and calculated {len(medians)} condition medians.")


if __name__ == "__main__":
    main()
