"""Build or verify the offline UART v1 fixtures. No serial device is used."""

import argparse
import json
import struct
from binascii import crc_hqx
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "uart_v1"
SYNC = b"\xa5\x5a"
BOOT = 0x12345678
TIME = 4_295_967_296  # Exercises the high word of a uint64 timestamp.
AXES = (125_000, -250_000, 9_806_650, -1, 500_000, -1_250_000)
GOLDEN = bytes.fromhex(
    "A5 5A 01 01 28 00 78 56 34 12 2A 00 00 00 40 42 "
    "0F 00 01 00 00 00 48 E8 01 00 70 2F FC FF 3A A3 "
    "95 00 FF FF FF FF 20 A1 07 00 30 ED EC FF A8 FA"
)


def frame(seq, time_us, *, boot=BOOT, axes=AXES):
    body = struct.pack("<BBHIIQ6i", 1, 1, 40, boot, seq, time_us, *axes)
    return SYNC + body + struct.pack("<H", crc_hqx(body, 0xFFFF))


def vectors():
    a = frame(42, TIME)
    b = frame(43, TIME + 19_231)
    c = frame(44, TIME + 38_462)
    d = frame(45, TIME + 57_693)
    damaged = bytearray(a)
    damaged[22] ^= 1
    return {
        "valid": a,
        "joined": a + b,
        "truncated": a[:31],
        "cut_then_good": a[:31] + b,
        "bad_crc": bytes(damaged),
        "bad_then_good": bytes(damaged) + b,
        "bad_length": a[:4] + b"\xff\xff" + a[6:] + b,
        "noise": b"\x00\x7f\xa5" + a,
        "embedded_sync": frame(42, TIME, axes=(0x5AA5, *AXES[1:])) + b,
        "sequence": (a + b + d + d + c + frame(46, TIME + 76_924)
                     + frame(47, TIME + 126_924)),
        "wrap": frame(0xFFFFFFFF, TIME) + frame(0, TIME + 19_231),
        "reboot": a + frame(0, 20_000, boot=BOOT + 1) + frame(1, 39_231, boot=BOOT + 1),
        "time_back": a + frame(43, TIME - 1),
    }


def reference_crc(data):
    """Independent MSB-first polynomial calculation for the fixture audit."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xFFFF
    return crc


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_timeline(name, data, expected):
    """Check the labelled pairs at known offsets in the timeline fixtures."""
    events = []
    eligible = []
    latest = None
    adjacent = False
    for pos, seq in expected["frames"]:
        boot = int.from_bytes(data[pos + 6:pos + 10], "little")
        time_us = int.from_bytes(data[pos + 14:pos + 22], "little")
        if latest is None:
            events.append("start")
        elif boot != latest[0]:
            events.append("restart")
        else:
            delta = (seq - latest[1]) % (1 << 32)
            if delta == 0 or delta > (1 << 31):
                events.append("duplicate" if delta == 0 else "late")
                adjacent = False
                continue
            if delta == 1 << 31 or time_us <= latest[2]:
                events.append("ambiguous" if delta == 1 << 31 else "clock_discontinuity")
            else:
                events.append("next" if delta == 1 else f"gap:{delta - 1}")
                if adjacent and delta == 1:
                    eligible.append([pos, time_us - latest[2]])
        latest = (boot, seq, time_us)
        adjacent = True
    require(events == expected["events"], f"{name}: event labels")
    require(eligible == expected["eligible_us"], f"{name}: timestamp pairs")


def audit(name, data, expected):
    """Inspect complete files by byte offset, without a streaming decoder."""
    valid = []
    bad_crc = []
    bad_header = []
    incomplete = []
    for pos in range(len(data) - 1):
        if not data.startswith(SYNC, pos) or (valid and pos < valid[-1][0] + 48):
            continue
        packet = data[pos:pos + 48]
        if len(packet) >= 6 and packet[2:6] != bytes.fromhex("01 01 28 00"):
            bad_header.append(pos)
        elif len(packet) < 48:
            incomplete.append(pos)
        elif reference_crc(packet[2:46]) != int.from_bytes(packet[46:], "little"):
            bad_crc.append(pos)
        else:
            valid.append([pos, int.from_bytes(packet[10:14], "little")])
    require(valid == expected["frames"], f"{name}: valid offsets or sequences")
    require(bad_crc == expected.get("bad_crc", []), f"{name}: CRC offsets")
    require(bad_header == expected.get("bad_header", []), f"{name}: bad headers")
    require(incomplete == expected.get("incomplete", []), f"{name}: incomplete offsets")
    if "events" in expected:
        check_timeline(name, data, expected)
    for chunks in expected.get("chunks", []):
        require(min(chunks) > 0 and sum(chunks) == len(data), f"{name}: chunk sizes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, help="Write .bin files to a new directory")
    args = parser.parse_args()
    cases = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))
    generated = vectors()
    require(generated.keys() == cases.keys(), "fixture names differ")
    require(crc_hqx(b"123456789", 0xFFFF) == reference_crc(b"123456789") == 0x29B1,
            "CRC known-answer test")
    require(generated["valid"] == GOLDEN, "golden frame changed")
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
    else:
        require({f.stem for f in FIXTURES.glob("*.bin")} == set(cases), "fixture inventory")

    for name, data in generated.items():
        audit(name, data, cases[name])
        if args.export:
            (args.export / f"{name}.bin").write_bytes(data)
        else:
            require(data == (FIXTURES / f"{name}.bin").read_bytes(), f"{name}: byte mismatch")
    print(f"Verified {len(cases)} synthetic vectors, the golden frame and CRC check value.")


if __name__ == "__main__":
    main()
