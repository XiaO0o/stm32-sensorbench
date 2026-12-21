"""Synthetic mixed streams and fault cases. No serial device is opened."""

from binascii import crc_hqx
from io import BytesIO
from struct import pack

import pytest

from host.check_control import FIRST, REOPEN, UNKNOWN, malformed, replay
from host.control import START, STATUS, STOP, Client, request
from host.decoder import Decoder, Frame, Rejection, Reply


def packet(kind, payload):
    fields = pack("<BBH", 1, kind, len(payload)) + payload
    return b"\xa5\x5a" + fields + pack("<H", crc_hqx(fields, 65535))


def response(rid, op, running, queued, boot, count):
    return packet(3, pack("<I4B8I", rid, op, op == UNKNOWN, running, queued,
                          boot, count, count, 0, 0, 0, 0, 0))


def sample(seq):
    return packet(1, pack("<IIQ6i", 123, seq, 19000 * seq, *range(6)))


def test_c_vectors_and_split_mixed_records():
    assert request(0x125aa578, START) == bytes.fromhex("a55a0102050078a55a1201f7a0")
    reply = bytes.fromhex("a55a0103280078a55a1201000101785634120f00000006000000"
                          "02000000030000000400000003000000040000005cc5")
    expected = Reply(48, 0x125aa578, 1, 0, 1, 1, 0x12345678, 15, 6, 2, 3, 4, 3, 4)
    data = sample(0) + reply + sample(1)
    for i in range(len(data) + 1):
        decoder = Decoder(replies=True)
        a, b, c = decoder.feed(data[:i]) + decoder.feed(data[i:])
        assert isinstance(a, Frame) and a.seq == 0
        assert b == expected
        assert isinstance(c, Frame) and c.seq == 1
    assert Decoder().feed(reply)[0] == Rejection(0, "bad_header")


def test_stale_reply_wrong_opcode_and_timeout(monkeypatch):
    fresh = response(5, STATUS, 0, 0, 123, 0)
    rx, tx = BytesIO(), BytesIO()
    client = Client(BytesIO(), rx, tx)
    client.next_id = 5
    stale = response(4, STATUS, 0, 0, 100, 0) + response(5, STOP, 0, 0, 100, 0)
    stream = stale + fresh[:12] + fresh
    monkeypatch.setattr("host.control.serial_chunks", lambda *_: [stream])
    assert client.command(STATUS).boot_id == 123
    assert rx.getvalue() == stream and tx.getvalue() == request(5, STATUS)
    with pytest.raises(TimeoutError):
        client.command(STATUS)


def synthesize(root, queued, reboot=False):
    for name, commands, rid, count in (("first", FIRST, 1, 0), ("reopen", REOPEN, 99, 50)):
        running = name == "reopen"
        boot = 456 if running and reboot else 123
        tx, rx = bytearray(), bytearray(b"old bytes")
        for i, op in enumerate(commands):
            if name == "first" and i == 2:
                tx.extend(malformed(rid))
                rid += 2
            tx.extend(request(rid, op))
            if running:
                # Include one frame already in flight at the STOP request.
                rx.extend(sample(count))
                count += 1
            if op in (START, STOP):
                running = op == START
            rx.extend(response(rid, op, running, queued, boot, count))
            rid += 1
        (root / f"{name}-tx.bin").write_bytes(tx)
        (root / f"{name}-rx.bin").write_bytes(rx)


@pytest.mark.parametrize("queued", [False, True])
def test_two_connections(tmp_path, queued):
    synthesize(tmp_path, queued)
    report = replay(tmp_path, queued)
    assert report["first"]["frames"] == 5
    assert report["reopen"]["frames"] == 1
    # Sequence 50 precedes the fresh STATUS. Only 51 is in the verified window.
    assert report["reopen"]["prefix_bytes"] == len(b"old bytes") + 48
    assert report["reopen"]["replies"][0]["sent"] == 51
    assert report["reopen"]["replies"][-1]["sent"] == 52


def test_reboot(tmp_path):
    synthesize(tmp_path, False, reboot=True)
    with pytest.raises(ValueError, match="rebooted"):
        replay(tmp_path, False)


@pytest.mark.parametrize("fault", ["crc", "idle", "text", "short", "counter", "tx"])
def test_invalid_trace(tmp_path, fault):
    synthesize(tmp_path, True)
    path = tmp_path / "reopen-rx.bin"
    data = bytearray(path.read_bytes())
    if fault == "crc":
        data[-1] ^= 1
    elif fault == "idle":
        data.extend(sample(52))
    elif fault == "text":
        data.extend(b"log")
    elif fault == "short":
        del data[-1]
    elif fault == "counter":
        data[-48:] = response(101, STATUS, False, True, 123, 53)
    else:
        path = tmp_path / "first-tx.bin"
        data = path.read_bytes()[:-1]
    path.write_bytes(data)
    with pytest.raises(ValueError):
        replay(tmp_path, True)
