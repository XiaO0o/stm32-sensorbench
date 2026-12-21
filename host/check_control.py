"""Check a freshly booted control build, then replay the two serial connections."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from time import sleep

import serial

from .control import START, STATUS, STOP, Client, request
from .decoder import FRAME_SIZE, Decoder, Frame, Reply

UNKNOWN = 0xFF
FIRST = (STATUS, UNKNOWN, STATUS, START, START, STATUS, UNKNOWN, STOP, STOP, STATUS,
         START, STATUS)
REOPEN = (STATUS, STOP, STATUS)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def malformed(rid):
    """One damaged START followed by a partial START, neither requiring a reply."""
    bad = bytearray(request(rid, START))
    bad[-1] ^= 1
    return bytes(bad) + request((rid + 1) & 0xFFFFFFFF, START)[:8]


def exercise(port, root, name, commands, queued, boot=None):
    with (serial.Serial(port, 115200, timeout=0.02, write_timeout=1) as link,
          (root / f"{name}-rx.bin").open("xb") as rx,
          (root / f"{name}-tx.bin").open("xb") as tx):
        client = Client(link, rx, tx)
        for i, opcode in enumerate(commands):
            if name == "first" and i == 2:
                client.send(malformed(client.next_id))
                client.next_id = (client.next_id + 2) & 0xFFFFFFFF
            reply = client.command(opcode)
            print(name, reply, flush=True)
            require(reply.queued == queued, "unexpected firmware variant")
            if boot is None:
                boot = reply.boot_id
                require(reply.running == 0 and reply.reads == 0, "start after a fresh reset")
            require(reply.boot_id == boot, "device rebooted")
            if opcode in (START, STOP, UNKNOWN) or i == 0:
                client.listen(0.25)
    return boot


def verify(root, name, commands, queued, previous=None):
    """Check bytes from the first matching STATUS through the final snapshot."""
    raw = (root / f"{name}-rx.bin").read_bytes()
    tx = (root / f"{name}-tx.bin").read_bytes()
    rid = int.from_bytes(tx[6:10], "little")
    decoder = Decoder(replies=True)
    records = decoder.feed(raw) + decoder.finish()
    first = next((i for i, r in enumerate(records) if isinstance(r, Reply)
                  and r.request_id == rid and r.opcode == STATUS), None)
    require(first is not None, "no fresh STATUS")
    offset = records[first].offset
    snapshots = []
    expected_tx = bytearray()
    running = previous is not None
    seq = records[first].reads
    boot = records[first].boot_id
    last_time = None
    if previous is None:
        require(seq == 0, "acquisition before START")
    else:
        require(boot == previous.boot_id, "device rebooted on reopen")
        require(rid != previous.request_id, "reused reconnect ID")
        require(seq > previous.reads, "no progress across port close")
    frames = 0
    for record in records[first:]:
        require(record.offset == offset, "unframed bytes")
        offset += FRAME_SIZE
        require(isinstance(record, (Frame, Reply)), f"damaged record: {record}")
        require(record.boot_id == boot, "unexpected boot ID")
        if isinstance(record, Frame):
            require(running, "data while idle")
            require(record.seq == seq, "sequence mismatch")
            require(last_time is None or record.t_us > last_time, "nonmonotonic time")
            last_time = record.t_us
            seq = (seq + 1) & 0xFFFFFFFF
            frames += 1
            continue
        i = len(snapshots)
        require(i < len(commands), "extra reply")
        opcode = commands[i]
        if name == "first" and i == 2:
            expected_tx.extend(malformed(rid))
            rid = (rid + 2) & 0xFFFFFFFF
        expected_tx.extend(request(rid, opcode))
        require((record.request_id, record.opcode) == (rid, opcode), "wrong reply")
        rid = (rid + 1) & 0xFFFFFFFF
        require(record.result == int(opcode == UNKNOWN), "wrong command result")
        if opcode == START:
            running = True
        elif opcode == STOP:
            running = False
        require(record.running == running and record.queued == queued, "wrong state or build")
        require(record.reads == record.sent == seq, "counter mismatch")
        require(not any((record.dropped, record.tx_timeouts, record.read_errors,
                         record.conversion_errors)), "device error or drop")
        require(record.peak_depth <= (4 if queued else 0), "invalid queue depth")
        if snapshots and snapshots[-1].running and snapshots[-1].opcode in (START, UNKNOWN):
            require(record.reads > snapshots[-1].reads, "stream did not advance")
        snapshots.append(record)
    require(offset == len(raw), "unframed tail")
    require(len(snapshots) == len(commands) and tx == expected_tx, "incomplete exchange")
    require(frames > 0, "no data on this connection")
    return dict(prefix_bytes=snapshots[0].offset, frames=frames,
                replies=[asdict(r) for r in snapshots]), snapshots[-1]


def replay(root, queued):
    first, last = verify(root, "first", FIRST, queued)
    reopened, _ = verify(root, "reopen", REOPEN, queued, last)
    return dict(variant="B" if queued else "A", first=first, reopen=reopened)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--variant", choices=("A", "B"), required=True)
    cli.add_argument("--port", help="Omit to replay an existing directory")
    cli.add_argument("--run", type=Path, required=True)
    args = cli.parse_args()
    queued = args.variant == "B"
    if args.port:
        args.run.mkdir(parents=True, exist_ok=False)
        boot = exercise(args.port, args.run, "first", FIRST, queued)
        sleep(0.5)
        exercise(args.port, args.run, "reopen", REOPEN, queued, boot)
    report = replay(args.run, queued)
    if args.port:
        (args.run / "summary.json").write_text(json.dumps(report, indent=2) + "\n",
                                                encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
