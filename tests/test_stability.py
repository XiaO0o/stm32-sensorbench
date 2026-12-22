"""Long-window checks using synthetic UART bytes, without a board or real waits."""

import gzip
import hashlib
import json
import sys
from binascii import crc_hqx
from contextlib import nullcontext
from io import BytesIO
from struct import pack

import pytest

from host import trial
from host.benchmark import analyze, profile, replay
from host.compare import checked_run
from host.control import request
from host.stability import check_runs, time_bins

START = 2**32 - 1
BOOT = 17
PROFILES = [(26, 6, 600, 0x28, 0x24), (104, 7, 600, 0x48, 0x44), (52, 8, 1800, 0x38, 0x34)]


def packet(kind, payload):
    body = pack("<BBH", 1, kind, 40) + payload
    return b"\xa5\x5a" + body + pack("<H", crc_hqx(body, 0xFFFF))


def recording(hz, opcode, seconds, xl, gyro, fault=None):
    """Compress idle stretches into timestamp jumps. The run clock crosses 2**32."""
    end = START + seconds * 1_000_000
    period = round(1_000_000 / hz)
    ops = (3, opcode, 2, 3)
    tx = b"".join(request(i, op) for i, op in enumerate(ops))

    def reply(i):
        total = 6 if i >= 2 else 0
        return packet(3, pack("<I4B8I", i, ops[i], 0, i == 1, 1, BOOT,
                              total, total, 0, 0, 0, 0, 1))

    samples = []
    for i, stamp in enumerate((START - 1, START, START + period,
                               end - period - 1, end - 1, end)):
        boot = BOOT + int(fault == "reset" and i == 2)
        frame = packet(1, pack("<IIQ6i", boot, i, stamp, *range(6)))
        if fault == "crc" and i == 2:
            frame = frame[:-1] + bytes([frame[-1] ^ 1])
        samples.append(frame)
    summary = packet(4, pack("<IIQ6I", 1, BOOT, START, 4, 4, 0, 0, 0, 0))
    footer = packet(6, pack("<IIQ4IHBBI", 1, BOOT, end - int(fault == "early"), 1, 1, 0,
                            40 if fault == "delay" else 0, hz + int(fault == "rate"),
                            xl ^ (16 if fault == "xl" else 0), gyro ^ (4 if fault == "g" else 0),
                            60_000_000 if fault == "duration" else seconds * 1_000_000))
    chunks = [reply(0), reply(1), b"".join(samples), summary + footer + reply(2), reply(3)]
    return chunks, tx


@pytest.mark.parametrize("params", PROFILES)
def test_long_window_timing_and_readback(params):
    hz, _, seconds, xl, gyro = params
    chunks, tx = recording(*params)
    result, rows = analyze(b"".join(chunks), tx, "B", "normal", hz)
    assert (result["nominal_hz"], result["ctrl1_xl"], result["ctrl2_g"]) == (hz, xl, gyro)
    assert result["measured_s"] == seconds and result["resets"] == 0
    assert [r[2] for r in rows] == [1, 2, 3, 4]
    assert rows[-1][3] == result["end_us"] - 1
    m = result["metrics"]
    assert m["acquired_hz"] == m["delivered_hz"] == 4 / seconds
    assert m["eligible"] == 3 and m["excluded"] == 0
    assert m["pauses"] == 1
    assert m["max_ms"] == pytest.approx((rows[2][3] - rows[1][3]) / 1000 - 1000 / hz)
    assert result["anomalies"][0]["elapsed_us"] == rows[2][3] - START


@pytest.mark.parametrize("fault", ["early", "duration", "delay", "rate", "xl", "g", "reset"])
def test_reject_wrong_hardware_or_window(fault):
    chunks, tx = recording(*PROFILES[2], fault=fault)
    with pytest.raises(ValueError):
        analyze(b"".join(chunks), tx, "B", "normal", 52)


def test_gap_breaks_adjacency_and_records_detection_time():
    chunks, tx = recording(*PROFILES[1], fault="crc")
    result, rows = analyze(b"".join(chunks), tx, "B", "normal", 104)
    m = result["metrics"]
    assert m["pauses"] == 0 and m["missing_seq"] == m["excluded"] == 1
    assert result["session_bad_crc"] == 1 and result["counters"]["dropped"] == 0
    assert result["anomalies"] == [dict(event="gap:1", seq=3, t_us=rows[1][3],
                                        elapsed_us=rows[1][3] - START, dt_us=None)]


def test_require_the_selected_profile():
    assert profile("B", "normal", None) == (4, 52, 60)
    for args in [("A", "normal", 26), ("B", "delayed", 104), ("B", "normal", 208)]:
        with pytest.raises(ValueError):
            profile(*args)
    chunks, tx = recording(*PROFILES[0])
    rx = b"".join(chunks)
    for wrong in [None, 104, 52]:
        with pytest.raises(ValueError, match="TX trace"):
            analyze(rx, tx, "B", "normal", wrong)
    with pytest.raises(ValueError):
        analyze(rx[:-1], tx, "B", "normal", 26)


@pytest.mark.parametrize("params", PROFILES)
def test_serial_duration_and_offline_replay(params, tmp_path, monkeypatch):
    hz, _, seconds, _, _ = params
    chunks, tx = recording(*params)
    stream = iter(chunks)
    waits = []
    port = BytesIO()

    def receive(_, duration):
        waits.append(duration)
        yield next(stream)

    monkeypatch.setattr("host.control.randbits", lambda bits: 0)
    monkeypatch.setattr("host.control.serial_chunks", receive)
    monkeypatch.setattr(trial.serial, "Serial", lambda *_a, **_k: nullcontext(port))
    monkeypatch.setattr(trial, "build_info", lambda *_: {"synthetic": True})
    out, copy = tmp_path / "run", tmp_path / "replay"
    monkeypatch.setattr(sys, "argv", ["trial", "--variant", "B", "--load", "normal",
                                     "--port", "fake", "--image", "fake", "--order", "1",
                                     "--stability-hz", str(hz), "--out", str(out)])
    trial.main()
    assert waits[2] == 5 + seconds + 3
    assert port.getvalue() == tx
    meta = json.loads((out / "run.json").read_text())
    assert meta["complete"] and meta["nominal_hz"] == hz and meta["measured_s"] == seconds
    assert (meta["accel_range_g"], meta["gyro_range_dps"], meta["guard_s"]) == (4, 500, 3)
    monkeypatch.setattr(sys, "argv", ["trial", "--replay", str(out), "--out", str(copy)])
    trial.main()
    for name in ("samples.csv", "summary.json"):
        assert (out / name).read_bytes() == (copy / name).read_bytes()
    meta["measured_s"] = 60
    (out / "run.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="inconsistent recording profile"):
        trial.main()


def test_bins_preserve_boundary_interval_and_empty_window():
    result = dict(start_us=START, measured_s=30, nominal_hz=104,
                  metrics=dict(delivered=3, eligible=1, pauses=1))
    samples = [dict(t_us=START + us, seq=seq, dt_us=dt)
               for us, seq, dt in [(9_980_000, 1, ""), (10_000_000, 2, 20_000),
                                   (10_000_000, 2, ""), (10_030_000, 4, "")]]
    first, second, empty = time_bins(samples, "example", result)
    assert first["delivered"] == 1 and first["eligible"] == 0
    assert second["delivered"] == 2 and second["eligible"] == second["pauses"] == 1
    assert second["max_ms"] == second["p95_ms"] == pytest.approx(20 - 1000 / 104)
    assert empty["delivered_hz"] == 0 and empty["p95_ms"] is None


def test_campaign_replay_and_archive_integrity(tmp_path):
    with pytest.raises(ValueError, match="three stability runs"):
        check_runs(tmp_path)
    for i, params in enumerate(PROFILES, 1):
        hz, _, seconds, _, _ = params
        folder = tmp_path / f"synthetic-{hz}"
        folder.mkdir()
        chunks, tx = recording(*params)
        traces = {}
        for name, data in [("rx.bin", b"".join(chunks)), ("tx.bin", tx)]:
            (folder / name).write_bytes(data)
            traces[name] = hashlib.sha256(data).hexdigest()
        meta = dict(complete=True, run_id=folder.name, order=i, variant="B", load="normal",
                    board="b_u585i_iot02a", imu="ISM330DHCX", uart="115200 8N1",
                    gyro_range_dps=500, accel_range_g=4, stability_hz=hz, nominal_hz=hz,
                    measured_s=seconds, warmup_s=5, traces=traces,
                    build={"inputs": {"stability.conf": "synthetic"}})
        (folder / "run.json").write_text(json.dumps(meta))
        replay(folder, folder, "B", "normal", hz)
        csv_path = folder / "samples.csv"
        (folder / "samples.csv.gz").write_bytes(gzip.compress(csv_path.read_bytes()))
        csv_path.unlink()
    runs, windows = check_runs(tmp_path)
    assert [r["nominal_hz"] for r in runs] == [26, 104, 52]
    assert len(windows) == 300 and windows[-1]["end_s"] == 1800
    with pytest.raises(ValueError, match="incompatible profile"):
        checked_run(folder)
    (folder / "samples.csv.gz").write_bytes(gzip.compress(b"tampered"))
    with pytest.raises(ValueError, match="replay differs"):
        check_runs(tmp_path)
