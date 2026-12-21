"""Single-outstanding-request UART v1 client for a port with a short read timeout."""

from binascii import crc_hqx
from secrets import randbits
from struct import pack

from .capture import serial_chunks
from .decoder import CRC, SYNC, Decoder, Reply

START, STOP, STATUS = 1, 2, 3


def request(request_id: int, opcode: int) -> bytes:
    fields = pack("<BBHIB", 1, 2, 5, request_id, opcode)
    return SYNC + fields + CRC.pack(crc_hqx(fields, 0xFFFF))


class Client:
    """Use a fresh instance on each open. Preserve every received byte before decoding."""

    def __init__(self, port, rx, tx, *, benchmark=False):
        self.port = port
        self.rx = rx
        self.tx = tx
        self.decoder = Decoder(replies=True, benchmark=benchmark)
        self.next_id = randbits(32)

    def send(self, data: bytes):
        count = self.port.write(data)
        self.tx.write(data[:count])
        self.tx.flush()
        if count != len(data):
            raise OSError("short UART write")

    def records(self, seconds):
        for chunk in serial_chunks(self.port, seconds):
            self.rx.write(chunk)
            self.rx.flush()
            yield from self.decoder.feed(chunk)

    def command(self, opcode: int, timeout=1.0) -> Reply:
        rid = self.next_id
        self.next_id = (rid + 1) & 0xFFFFFFFF
        self.send(request(rid, opcode))
        for record in self.records(timeout):
            if (isinstance(record, Reply) and record.request_id == rid
                    and record.opcode == opcode):
                return record
        raise TimeoutError(f"No matching reply for {rid=} {opcode=}")

    def listen(self, seconds):
        for _ in self.records(seconds):
            pass
