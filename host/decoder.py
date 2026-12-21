"""Incrementally decode UART v1 bytes from a single connection."""

from binascii import crc_hqx
from dataclasses import dataclass
from struct import Struct

SYNC = b"\xa5\x5a"
HEADER = SYNC + b"\x01\x01\x28\x00"
REPLY_HEADER = SYNC + b"\x01\x03\x28\x00"
REPLY = Struct("<I4B8I")
PAYLOAD = Struct("<IIQ6i")
CRC = Struct("<H")
FRAME_SIZE = len(HEADER) + PAYLOAD.size + CRC.size


@dataclass(frozen=True)
class Frame:
    offset: int
    boot_id: int
    seq: int
    t_us: int
    axes: tuple[int, ...]  # Native XYZ acceleration, then XYZ gyro, in millionths.


@dataclass(frozen=True)
class Reply:
    offset: int
    request_id: int
    opcode: int
    result: int
    running: int
    queued: int
    boot_id: int
    reads: int
    sent: int
    dropped: int
    read_errors: int
    conversion_errors: int
    tx_timeouts: int
    peak_depth: int


@dataclass(frozen=True)
class Telemetry:
    offset: int
    kind: int
    payload: bytes


@dataclass(frozen=True)
class Rejection:
    offset: int
    reason: str


class Decoder:
    def __init__(self, *, replies=False, benchmark=False):
        self._replies = replies or benchmark
        self._benchmark = benchmark
        self._buffer = bytearray()
        self._offset = 0  # Absolute byte offset of the first buffered byte.

    def feed(self, chunk: bytes) -> list[Frame | Reply | Telemetry | Rejection]:
        """Return complete records in wire order and retain only a partial frame."""
        buf = self._buffer
        buf.extend(chunk)
        records = []
        pos = 0
        while pos < len(buf):
            pos = buf.find(SYNC, pos)
            if pos < 0:
                # A read can end between A5 and 5A.
                pos = len(buf) - 1 if buf.endswith(SYNC[:1]) else len(buf)
                break
            if len(buf) - pos < len(HEADER):
                break

            offset = self._offset + pos
            reply = self._replies and buf.startswith(REPLY_HEADER, pos)
            kind = buf[pos + 3]
            report = (self._benchmark and kind in (4, 5, 6) and buf[pos + 2] == 1
                      and buf[pos + 4:pos + 6] == b"\x28\x00")
            if not (reply or report or buf.startswith(HEADER, pos)):
                records.append(Rejection(offset, "bad_header"))
                pos += 1
                continue
            if len(buf) - pos < FRAME_SIZE:
                break

            crc_pos = pos + FRAME_SIZE - CRC.size
            stored, = CRC.unpack_from(buf, crc_pos)
            if crc_hqx(buf[pos + len(SYNC):crc_pos], 0xFFFF) != stored:
                records.append(Rejection(offset, "bad_crc"))
                # A truncated packet may already contain the next frame's sync.
                pos += 1
                continue

            if report:
                records.append(Telemetry(offset, kind, bytes(buf[pos + len(HEADER):crc_pos])))
            elif reply:
                records.append(Reply(offset, *REPLY.unpack_from(buf, pos + len(HEADER))))
            else:
                boot, seq, t_us, *axes = PAYLOAD.unpack_from(buf, pos + len(HEADER))
                records.append(Frame(offset, boot, seq, t_us, tuple(axes)))
            pos += FRAME_SIZE

        del buf[:pos]
        self._offset += pos
        return records

    def finish(self) -> list[Rejection]:
        """Discard any unfinished candidate at EOF or disconnect, never on timeout."""
        tail = [Rejection(self._offset, "incomplete")] if self._buffer else []
        self._buffer.clear()
        self._offset = 0
        return tail
