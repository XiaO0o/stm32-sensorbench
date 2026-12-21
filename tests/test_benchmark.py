"""Synthetic experiment records. No physical timing claims."""

import json
import sys
from binascii import crc_hqx
from contextlib import nullcontext
from io import BytesIO
from struct import pack

import pytest

from host import trial
from host.benchmark import analyze, measure
from host.control import request
from host.decoder import Decoder, Frame, Telemetry

BOOT = 7
START = 5_000_000
END = START + 60_000_000


def packet(kind, payload):
    assert len(payload) == 40
    body = pack("<BBH", 1, kind, 40) + payload
    return b"\xa5\x5a" + body + pack("<H", crc_hqx(body, 0xFFFF))


def sample(seq, stamp):
    return packet(1, pack("<IIQ6i", BOOT, seq, stamp, *range(6)))


def trace(queued=False, delayed=False, fault=None):
    opcode = 5 if delayed else 4
    ops = (3, opcode, 2, 3)
    tx = b"".join(request(i, op) for i, op in enumerate(ops))
    dropped = int(fault == "drop")
    peak = 4 if dropped else 0

    def reply(i):
        total = 3002 if i >= 2 else 0
        loss = dropped if total else 0
        return packet(3, pack("<I4B8I", i, ops[i], 0, i == 1, queued, BOOT,
                              total, total - loss, loss, 0, 0, 0, peak))

    chunks = [reply(0), reply(1), sample(0, START - 1)]
    events = []
    sent = 0
    for seq in range(1, 3001):
        if dropped and seq == 80:
            continue
        stamp = START + (seq - 1) * 20000
        frame = sample(seq, stamp)
        if fault == "crc" and seq == 50:
            frame = frame[:-1] + bytes([frame[-1] ^ 1])
        if fault == "reset" and seq == 300:
            frame = packet(1, pack("<IIQ6i", BOOT + 1, seq, stamp, *range(6)))
        chunks.append(frame)
        sent += 1
        if delayed and sent % 100 == 0:
            events.append(packet(5, pack("<4IQQQ", 1, BOOT, sent, seq + (fault == "trigger"),
                                         stamp + 4200, stamp + 44700, 0)))
    chunks.append(sample(3001, END))
    chunks.append(packet(4, pack("<IIQ6I", 1, BOOT, START, 3000, sent + (fault == "count"),
                                 dropped, 0, 0, 0)))
    chunks.extend(events[:-1] if fault == "event" else events)
    chunks.append(packet(6, pack("<IIQ6I", 1, BOOT, END - 1 if fault == "short" else END + 1000000,
                                 1, peak, len(events), delayed * 40, 100, 60000000)))
    chunks.extend([reply(2), reply(3)])
    return b"".join(chunks), tx


@pytest.mark.parametrize("variant", ["A", "B"])
@pytest.mark.parametrize("load", ["normal", "delayed"])
def test_matrix_and_boundaries(variant, load):
    rx, tx = trace(variant == "B", load == "delayed")
    result, rows = analyze(rx, tx, variant, load)
    assert len(rows) == 3000
    assert rows[0][3] == START and rows[-1][3] < END
    assert result["metrics"]["eligible"] == 2999
    assert result["metrics"]["acquired_hz"] == result["metrics"]["delivered_hz"] == 50
    assert result["metrics"]["p95_ms"] == pytest.approx(20 - 1000 / 52)
    assert len(result["injections"]) == (30 if load == "delayed" else 0)


@pytest.mark.parametrize("fault", ["short", "reset", "count", "event", "trigger"])
def test_reject_invalid_run(fault):
    with pytest.raises(ValueError):
        analyze(*trace(True, True, fault), "B", "delayed")


def test_reject_incomplete_and_wrong_condition():
    rx, tx = trace()
    with pytest.raises(ValueError):
        analyze(rx[:-1], tx, "A", "normal")
    with pytest.raises(ValueError):
        analyze(rx, tx, "A", "delayed")


@pytest.mark.parametrize("fault", ["crc", "drop"])
def test_keep_loss_categories_separate(fault):
    result, rows = analyze(*trace(True, True, fault), "B", "delayed")
    assert result["session_bad_crc"] == int(fault == "crc")
    assert result["counters"]["dropped"] == int(fault == "drop")
    assert result["metrics"]["missing_seq"] == result["metrics"]["excluded"] == 1
    assert len(rows) == 2999
    assert len(result["injections"]) == (29 if fault == "drop" else 30)


def test_long_interval_and_wrap():
    frames = [Frame(0, BOOT, i, t, (0,) * 6) for i, t in
              [(0xFFFFFFFF, START), (0, START + 45000), (1, START + 65000)]]
    counts = {"reads": 3, "sent": 3, "tx_timeouts": 0}
    result, _ = measure(frames, START, 0xFFFFFFFF, counts)
    assert result["pauses"] == 1
    assert result["max_ms"] == pytest.approx(45 - 1000 / 52)


def test_report_split_across_serial_reads():
    data = packet(4, bytes(40))
    for cut in range(len(data)):
        decoder = Decoder(benchmark=True)
        assert decoder.feed(data[:cut]) + decoder.feed(data[cut:]) == [Telemetry(0, 4, bytes(40))]


def test_record_replay_and_tamper(tmp_path, monkeypatch):
    rx, tx = trace(True, True)
    out = tmp_path / "synthetic"
    link = BytesIO()
    # STATUS, delayed start, listen, STOP (including the report), final STATUS.
    chunks = iter([rx[:48], rx[48:96], rx[96:3004 * 48],
                   rx[3004 * 48:-48], rx[-48:]])
    monkeypatch.setattr("host.control.randbits", lambda bits: 0)
    monkeypatch.setattr("host.control.serial_chunks", lambda *_: [next(chunks)])
    monkeypatch.setattr(trial.serial, "Serial", lambda *_a, **_k: nullcontext(link))
    monkeypatch.setattr(trial, "build_info", lambda *_: {"synthetic": True})
    monkeypatch.setattr(sys, "argv", ["trial", "--port", "fake", "--variant", "B",
                                     "--load", "delayed", "--order", "1",
                                     "--image", "fake", "--out", str(out)])
    trial.main()
    assert link.getvalue() == tx
    assert (out / "rx.bin").read_bytes() == rx
    assert json.loads((out / "run.json").read_text())["complete"]
    with pytest.raises(FileExistsError):
        trial.main()
    copy = tmp_path / "copy"
    monkeypatch.setattr(sys, "argv", ["trial", "--replay", str(out), "--out", str(copy)])
    trial.main()
    for name in ("samples.csv", "summary.json"):
        assert (out / name).read_bytes() == (copy / name).read_bytes()
    (out / "rx.bin").write_bytes(rx[:-1])
    with pytest.raises(ValueError, match="modified trace"):
        trial.main()
