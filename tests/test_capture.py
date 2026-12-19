"""Exercise the host pipeline without opening any hardware port."""

import csv
import json
from pathlib import Path
from xml.etree import ElementTree

import pytest
import serial

from host import capture
from host.plot import plot_run, timing_figure

ROOT = Path(__file__).parent / "fixtures" / "uart_v1"
CASES = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize("name", CASES)
def test_file_replay(name, tmp_path):
    path = ROOT / f"{name}.bin"
    out = tmp_path / name
    capture.main(["--replay", str(path), "--synthetic", "--out", str(out)])
    assert (out / "raw.bin").read_bytes() == path.read_bytes()
    report = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert report["complete"] and report["source"]["kind"] == "synthetic replay"
    counts = report["counts"]
    case = CASES[name]
    rows = read_csv(out / "samples.csv")
    assert counts["raw_bytes"] == path.stat().st_size
    assert counts["frames"] == len(rows)
    assert [[int(r["offset"]), int(r["seq"])] for r in rows] == case["frames"]
    errors = read_csv(out / "errors.csv")
    for reason in ("bad_crc", "bad_header", "incomplete"):
        offsets = [int(r["offset"]) for r in errors if r["reason"] == reason]
        assert offsets == case.get(reason, [])
        assert counts[reason] == len(offsets)
    if "events" in case:
        assert [r["event"] for r in rows] == case["events"]
        assert [[int(r["offset"]), int(r["dt_us"])] for r in rows
                if r["dt_us"]] == case["eligible_us"]
        assert counts["eligible"] == len(case["eligible_us"])
        assert counts["excluded"] == len(rows) - 1 - counts["eligible"]
    if name == "valid":
        assert rows == [dict(offset="0", boot_id="305419896", seq="42", t_us="4295967296",
                             ax_m_s2="0.125000", ay_m_s2="-0.250000", az_m_s2="9.806650",
                             gx_rad_s="-0.000001", gy_rad_s="0.500000", gz_rad_s="-1.250000",
                             event="start", dt_us="")]
    if name == "sequence":
        assert counts["missing_seq"] == 1
        assert plot_run(out).read_bytes().startswith(b"\x89PNG")
        svg = ElementTree.parse(out / "timing.svg")
        assert svg.find(".//*[@id='pauses']") is not None


def test_plot_preserves_arrival_order_and_interval_eligibility(tmp_path):
    data = (ROOT / "sequence.bin").read_bytes()
    out = tmp_path / "sequence"
    info = capture.record([data], out, {"kind": "synthetic replay"})
    top, timing = timing_figure(read_csv(out / "samples.csv"), info).axes
    assert top.get_shared_x_axes().joined(top, timing)
    assert [t.get_text() for t in top.texts] == ["42", "43", "45", "45", "44", "46", "47"]
    marks = {c.get_gid(): c.get_offsets().tolist() for c in timing.collections}
    assert marks["regular"] == [[2, 19.231]]
    assert marks["pauses"] == [[7, 50.0]]
    assert [x for x, _ in marks["excluded"]] == [3, 4, 5, 6]
    assert all(y < 0 for _, y in marks["excluded"])


def test_dense_plot_does_not_fill_missing_intervals(tmp_path):
    data = (ROOT / "valid.bin").read_bytes() * 100
    out = tmp_path / "duplicates"
    info = capture.record([data], out, {"kind": "synthetic replay"})
    info["complete"] = False
    top, timing = timing_figure(read_csv(out / "samples.csv"), info).axes
    assert "incomplete" in top.get_title(loc="right")
    assert "0 eligible" in timing.get_title(loc="right")
    assert {c.get_gid(): len(c.get_offsets()) for c in timing.collections} == {
        "regular": 0, "pauses": 0, "excluded": 99,
    }


def test_raw_bytes_saved_before_decode(tmp_path, monkeypatch):
    data = (ROOT / "bad_crc.bin").read_bytes()
    out = tmp_path / "capture"

    def fail(self, chunk):
        assert (out / "raw.bin").read_bytes() == data
        raise RuntimeError("decoder failed")

    monkeypatch.setattr(capture.Decoder, "feed", fail)
    with pytest.raises(RuntimeError, match="decoder failed"):
        capture.record([data], out, {})
    with pytest.raises(FileExistsError):
        capture.record([], out, {})
    assert (out / "raw.bin").read_bytes() == data


def test_disconnect_after_partial_read(tmp_path):
    data = (ROOT / "cut_then_good.bin").read_bytes()

    def interrupted():
        yield data[:31]
        raise serial.SerialException("disconnected")

    out = tmp_path / "incomplete"
    with pytest.raises(serial.SerialException):
        capture.record(interrupted(), out, {})
    assert (out / "raw.bin").read_bytes() == data[:31]
    assert read_csv(out / "errors.csv") == [dict(offset="0", reason="incomplete")]
    report = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert not report["complete"]
    assert report["failure"] == "SerialException"
    assert report["counts"]["incomplete"] == 1


def test_serial_loopback(tmp_path, monkeypatch):
    data = (ROOT / "bad_then_good.bin").read_bytes()
    device = serial.serial_for_url("loop://", baudrate=115200, timeout=0.1)
    device.write(data)
    monkeypatch.setattr(capture.serial, "Serial", lambda *a, **kw: device)
    # Simulate a finite capture without waiting for a wall-clock deadline.
    clock = iter([0, 0, 2])
    monkeypatch.setattr(capture, "monotonic", clock.__next__)
    out = tmp_path / "loop"
    capture.main(["--port", "mock", "--seconds", "1", "--out", str(out)])
    assert not device.is_open
    assert (out / "raw.bin").read_bytes() == data
    assert read_csv(out / "samples.csv")[0]["seq"] == "43"
    assert read_csv(out / "errors.csv") == [dict(offset="0", reason="bad_crc")]


def test_replaying_saved_bytes_reproduces_csv(tmp_path):
    # 4096 does not divide evenly into frames. Exercise several read boundaries.
    packet = (ROOT / "bad_then_good.bin").read_bytes()
    data = packet * 100
    original = tmp_path / "original"
    replay = tmp_path / "replay"
    capture.record([data], original, {"kind": "synthetic replay"})
    raw = original / "raw.bin"
    capture.main(["--replay", str(raw), "--synthetic", "--out", str(replay)])
    assert len(read_csv(replay / "samples.csv")) == 100
    assert len(read_csv(replay / "errors.csv")) == 100
    for name in ("raw.bin", "samples.csv", "errors.csv"):
        assert (original / name).read_bytes() == (replay / name).read_bytes()
