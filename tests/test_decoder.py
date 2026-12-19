"""Check the streaming receiver against the independent Day 5 expectations."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from host.decoder import Decoder, Frame, Rejection
from host.timing import Timeline

ROOT = Path(__file__).parent / "fixtures" / "uart_v1"
CASES = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
GOLDEN = (ROOT / "valid.bin").read_bytes()


def decode(chunks):
    decoder = Decoder()
    records = []
    for chunk in chunks:
        records.extend(decoder.feed(chunk))
    return records + decoder.finish()


@pytest.mark.parametrize("name", CASES)
def test_fixture(name):
    data = (ROOT / f"{name}.bin").read_bytes()
    case = CASES[name]
    records = decode([data])
    frames = [r for r in records if isinstance(r, Frame)]
    assert [[f.offset, f.seq] for f in frames] == case["frames"]
    expected = [(i, key) for key in ("bad_crc", "bad_header", "incomplete")
                for i in case.get(key, [])]
    assert [(r.offset, r.reason) for r in records if isinstance(r, Rejection)] == sorted(expected)
    if "events" in case:
        timeline = Timeline()
        events = [timeline.observe(f) for f in frames]
        assert [event for event, dt in events] == case["events"]
        assert [[f.offset, dt] for f, (_, dt) in zip(frames, events)
                if dt is not None] == case["eligible_us"]

    for sizes in case.get("chunks", []):
        chunks = []
        start = 0
        for size in sizes:
            chunks.append(data[start:start + size])
            start += size
        assert start == len(data)
        assert decode(chunks) == records
    assert decode([bytes([byte]) for byte in data]) == records
    for cut in range(1, len(data)):
        assert decode([data[:cut], data[cut:]]) == records, cut


def test_every_truncated_prefix_recovers_next_frame():
    for cut in range(1, len(GOLDEN)):
        records = decode([GOLDEN[:cut], GOLDEN])
        assert [r.offset for r in records if isinstance(r, Frame)] == [cut]


def test_single_bit_damage_does_not_consume_next_frame():
    for bit in range(8 * len(GOLDEN)):
        broken = bytearray(GOLDEN)
        broken[bit // 8] ^= 1 << (bit % 8)
        records = decode([broken + GOLDEN[:1], GOLDEN[1:]])
        assert [r.offset for r in records if isinstance(r, Frame)] == [48], bit


def test_rejects_bad_header_without_waiting_for_payload():
    for i in (2, 3, 4, 5):
        header = bytearray(GOLDEN[:6])
        header[i] ^= 1
        assert Decoder().feed(header) == [Rejection(0, "bad_header")]


def test_timeout_preserves_bytes_but_disconnect_clears_them():
    decoder = Decoder()
    assert decoder.feed(GOLDEN[:1]) == []
    assert decoder.feed(b"") == []
    assert decoder.feed(GOLDEN[1:]) == decode([GOLDEN])
    assert decoder.feed(GOLDEN[:31]) == []
    assert decoder.finish() == [Rejection(48, "incomplete")]
    assert decoder.finish() == []
    assert decoder.feed(GOLDEN[31:]) == []
    assert decoder.feed(GOLDEN)[0].offset == 17


@pytest.mark.parametrize("step,dt,event", [
    (1 << 31, 1, "ambiguous"),
    (1, 0, "clock_discontinuity"),
    (1, -1, "clock_discontinuity"),
    (1, 1, "restart"),
])
def test_new_segment_starts_at_discontinuity(step, dt, event):
    first, = decode([GOLDEN])
    second = replace(first, boot_id=0 if event == "restart" else first.boot_id,
                     seq=first.seq + step, t_us=first.t_us + dt)
    timeline = Timeline()
    assert timeline.observe(first) == ("start", None)
    assert timeline.observe(second) == (event, None)
    third = replace(second, seq=second.seq + 1, t_us=second.t_us + 50_000)
    assert timeline.observe(third) == ("next", 50_000)
