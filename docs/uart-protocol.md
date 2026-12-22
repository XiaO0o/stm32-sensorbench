# SensorBench UART v1

[Issue #5](https://github.com/XiaO0o/stm32-sensorbench/issues/5) defines
one 48-byte IMU data frame for both firmware variants. The examples are
synthetic. The [Day 4 firmware](../firmware/imu_sample/README.md) still
outputs text. The [streaming receiver](../host/README.md) has passed
[offline checks](../results/day6/README.md) and a
[hardware capture and replay](../results/day7/README.md).

## Wire layout

Use 115200 baud, 8 data bits, no parity, one stop bit and no flow control.
Send bytes in increasing offset order. Multi-byte integers are little-endian.
Signed fields use two's complement. Write each field explicitly without
native C padding, delimiters, escaping or a trailing newline.

| Offset | Bytes | Field | Wire value or meaning |
| ---: | ---: | --- | --- |
| 0 | 2 | sync | Literal bytes `A5 5A` in that order |
| 2 | 1 | version | `01` |
| 3 | 1 | type | `01` for IMU data |
| 4 | 2 | payload_length | uint16, exactly 40 (`28 00`), offsets 6–45 only |
| 6 | 4 | boot_id | uint32, constant for this boot |
| 10 | 4 | seq | uint32 sample number |
| 14 | 8 | t_us | uint64 monotonic MCU time in microseconds |
| 22 | 4 | ax | int32, acceleration X |
| 26 | 4 | ay | int32, acceleration Y |
| 30 | 4 | az | int32, acceleration Z |
| 34 | 4 | gx | int32, angular velocity X |
| 38 | 4 | gy | int32, angular velocity Y |
| 42 | 4 | gz | int32, angular velocity Z |
| 46 | 2 | crc | uint16, low byte first |

The six axes use native ISM330DHCX X, Y, Z order. Encode each Zephyr
`sensor_value` as `val1 * 1_000_000 + val2` using a signed 64-bit
intermediate. Require a result in [−2147483648, 2147483647] before
narrowing. Count a conversion failure and discard the sample on overflow.
Divide each received integer by 1,000,000 for m/s² or rad/s. For example,
`FF FF FF FF` in gx means −0.000001 rad/s.

The initial profile is ±4 g (about ±39.23 m/s²), ±500 °/s (about
±8.73 rad/s) and nominal 52 Hz for both sensors. Record sensor ranges,
configured rate, axis convention and build revision in the run metadata.
The scale on the wire stays fixed. One microsecond is the timestamp
unit, not a measured accuracy guarantee.

The [control build](../firmware/imu_stream/README.md#binary-control) uses
types `02` and `03`. Reject unsupported types. Control traffic never advances the sample sequence or
the transmitted-data counter. Keep console output, debug logs and boot
banners off this UART when binary mode is active.

## Binary commands

Use the same sync, version, little-endian fields and CRC as the IMU frame.
The host sends one request at a time. The board answers with a complete
snapshot between data frames. The only supported lengths are fixed by type.

| Offset | Request (13 bytes, type 02) | Reply (48 bytes, type 03) |
| --- | --- | --- |
| 0–5 | `A5 5A 01 02 05 00` | `A5 5A 01 03 28 00` |
| 6–9 | uint32 request ID | Echoed ID |
| 10 | Opcode | Echoed opcode |
| 11–12 | CRC over offsets 2–10 | Result at 11, state at 12 |
| 13 | | Variant, 0 for A or 1 for B |
| 14–45 | | Eight uint32 values listed below |
| 46–47 | | CRC over offsets 2–45 |

In order, the words are boot ID, successful six-axis reads (next sequence),
completed data transmissions, queue drops, read errors, conversion errors,
data transmission timeouts and peak buffered depth. All counters accumulate
per boot. A reports zero for drops and depth. At a drained boundary, modulo
2^32, expect `reads = sent + dropped + conversion_errors + tx_timeouts`.
Local transmission completion does not guarantee reception.

| Opcode | Effect | Result |
| --- | --- | --- |
| 01 START | Enter RUNNING (1), then sample after the reply | 0 |
| 02 STOP | Stop new reads, finish pending sends, report IDLE (0) | 0 |
| 03 STATUS | Report the current state without changing it | 0 |
| Other | Preserve state | 1 |

Start in IDLE. Repeating START or STOP preserves the requested state.
Neither command resets counters. Reject malformed requests silently.
The board slides a 13-byte window by one byte after an invalid header or CRC.
A partial command has no effect until a valid request is complete.
For example, START with ID `0x125AA578` is `A5 5A 01 02 05 00 78 A5 5A 12 01 F7 A0`.

Choose a fresh 32-bit ID on each open, increment it per request and match
both ID and opcode. A timeout (host default 1 s) leaves the outcome unknown.
Query STATUS with a new ID before continuing. On reopen, discard the old
parser, preserve incoming bytes and exclude the prefix before that STATUS
reply from counter reconciliation. Check the boot ID before resuming.
Closing the host port does not command a stop. A reset starts a new run.

## Benchmark extension

Only builds with `CONFIG_SENSORBENCH_BENCHMARK` accept opcode 04
(normal) and 05 (delayed). Both start from IDLE. A busy start returns
result 2 and leaves the active run intact. Use one experiment per START
and STOP pair. The host sends STATUS, 04 or 05, STOP, then STATUS.
Keep the UART free of commands between the start reply and STOP.

The board defines the start of measurement as the clock reading just
after the start reply plus 5,000,000 µs. Count samples in the half-open
interval [start, start + 60,000,000 µs). Use the same MCU time base for
read failures, sampled when the error returns. In delayed mode the sender
requests a 40 ms sleep after every 100th successfully transmitted measured
frame. Wait timestamps bracket the sleep and include scheduling overhead.
The board keeps streaming outside the window until STOP, without injection.

After STOP freezes acquisition and the sender drains, the board emits
one type 04 record, zero or more type 05 records and one type 06 record
before the ordinary STOP reply. Each has the same 48-byte envelope and
CRC coverage as an IMU frame. The first two payload words are the start
request ID at offset 6 and boot ID at offset 10. The remaining fields are
unsigned little-endian integers with the widths below.

| Type | Offsets 14–45 in order | Meaning |
| --- | --- | --- |
| 04 | u64 + 6 × u32 | Window start in µs, measured reads, sends, drops, read errors, conversion errors, final TX timeouts |
| 05 | 2 × u32 + 3 × u64 | One-based send ordinal, sample sequence, before and after sleep in µs, reserved zero |
| 06 | u64 + 6 × u32 | STOP reception in µs, first measured sequence, peak buffered depth for measured offers, total injections, requested delay in ms, cadence in frames, window duration in µs |

The report counters reset per experiment. Standard replies retain the
boot totals, including warm-up and guard frames. A short window, changed
boot, damaged report or missing event invalidates the attempt.

### Queued stability runs

The optional `CONFIG_SENSORBENCH_STABILITY` build adds three timed
commands to the queued benchmark. Use a separate STATUS, start, STOP,
STATUS exchange for each run. The data frame, 5 s warm-up and half-open
MCU window rules are unchanged. No sleeps are injected.

| Start opcode | Nominal rate | Window | CTRL1_XL masked by 0xFC | CTRL2_G |
| --- | ---: | ---: | --- | --- |
| 06 | 26 Hz | 600 s | 0x28 | 0x24 |
| 07 | 104 Hz | 600 s | 0x48 | 0x44 |
| 08 | 52 Hz | 1,800 s | 0x38 | 0x34 |

The command opcode is byte 10 of a type 02 request. It is distinct
from the record type at byte 3. From IDLE, set both channels and verify
the settings before acknowledging a start. Result 3 means configuration
or verification failed. Stay idle and retry the entire configuration
on the next start. A timed start while running returns 2 without changing
the rate. Starting 01, 04 or 05 from IDLE restores the original 52 Hz.

For opcodes 06–08 only, the type 06 footer replaces the cadence word
with a little-endian uint16 nominal rate at offsets 38–39 and the actual
CTRL1_XL and CTRL2_G bytes read before warm-up at 40 and 41. Injection
count and delay must be zero. Duration at 42–45 remains uint32 in µs.
Reject a mismatch between request, reply, footer and recording profile.
Use the selected nominal period for timing errors and the 2T threshold.

## CRC and worked example

Use CRC-16/IBM-3740 (also called CRC-16/CCITT-FALSE).

| Parameter | Value |
| --- | --- |
| Width, polynomial | 16, `0x1021` |
| Initial value, final XOR | `0xFFFF`, `0x0000` |
| Reflect input, reflect output | false, false |
| Input | Exactly 44 bytes at offsets 2–45, in wire order |
| Check value | ASCII `123456789` without a terminator gives `0x29B1` |

Exclude the sync bytes and stored CRC. Process each input byte most
significant bit first. Send the resulting integer low byte first.
Equivalent calls for a complete packet are
`crc16_itu_t(0xFFFF, frame + 2, 44)` in Zephyr and
`binascii.crc_hqx(frame[2:46], 0xFFFF)` in Python.

The [golden frame](../tests/fixtures/uart_v1/valid.bin) is shown as
three consecutive 16-byte rows.

```text
A5 5A 01 01 28 00 78 56 34 12 2A 00 00 00 40 42
0F 00 01 00 00 00 48 E8 01 00 70 2F FC FF 3A A3
95 00 FF FF FF FF 20 A1 07 00 30 ED EC FF A8 FA
```

| Decoded field | Expected value |
| --- | --- |
| Boot, sequence | `0x12345678`, 42 |
| Timestamp | 4,295,967,296 µs (exercises the upper 32 bits) |
| Acceleration XYZ | +0.125000, −0.250000, +9.806650 m/s² |
| Angular velocity XYZ | −0.000001, +0.500000, −1.250000 rad/s |
| CRC | `0xFAA8`, transmitted as `A8 FA` |

## Sender and timing rules

1. Choose a new 32-bit boot identifier at MCU startup. Keep it across
   host reconnects and acquisition stops. A boot counter or a per-boot
   random value can repeat, so retain a separate host run identifier.
2. Wait for both new-data flags. Timestamp the successful six-axis
   fetch immediately, before conversion, queueing or UART output.
   Failed reads increment a separate counter and produce no frame.
3. Assign the next sequence number to each complete sample before
   sending (A) or attempting to enqueue (B). Start at zero per boot and
   increment modulo 2³². Never reuse a number after a drop or send error.
   Keep separate read, queue-drop, send and receive-error counters.
4. Use MCU time since boot. A uint64 rollback or repeated timestamp on
   a forward sequence breaks timing continuity. Do not infer elapsed
   time across a possible timestamp wrap or reset.

## Receiver and recovery rules

A serial read may contain a fragment, multiple frames or both. Preserve
raw bytes before parsing. For the v1 data-only receiver:

1. Find `A5 5A`. Preserve a trailing `A5` across reads. Wait for six
   bytes before checking version, type and length. Reject unsupported
   headers immediately, even if a corrupt length requests 65,535 bytes.
2. For a valid header, wait for 48 bytes. A partial read is normal. At
   end of capture or disconnect, record any incomplete candidate and
   clear it. Never join fragments across connections.
3. Check the CRC before decoding or updating counters for a sample.
   On a bad header or CRC, count the specific error and resume searching
   one byte after the candidate start. A later frame may start inside
   those 48 bytes. On success, consume exactly 48 bytes, including any
   sync-like bytes inside the payload. Process any remaining bytes.
4. A valid CRC does not establish freshness. Start a new timing segment
   at a reconnect, new run, acquisition restart or changed boot ID.
   Keep uncertain buffered records outside measured windows until the
   current run is identified. Never calculate a gap from the first
   received sequence number alone.

### Sequence classification

Within a segment compare to the latest forward sample using
`d = (seq - previous_seq) mod 2^32`. Comparisons assume fewer than
2³¹ samples of forward progress between observations.

| Condition | Action |
| --- | --- |
| d = 0 | Duplicate. Keep the reference, exclude this record from timing. |
| d = 1 | Next sample, including `0xFFFFFFFF` to zero. |
| 1 < d < 2³¹ | Forward gap of d − 1. Advance the reference and skip the interval. |
| d = 2³¹ | Ambiguous. Start a fresh segment at this record. |
| d > 2³¹ | Late or out of order. Keep the reference and exclude the record. |

For forward progress with a non-increasing timestamp, record a clock
discontinuity and start a fresh segment at that record. A gap alone
cannot distinguish a queue drop from a transport error.

Compute Δt only between adjacent CRC-valid data records in the same
measurement window and segment, with d = 1 and increasing timestamps.
Do not bridge a duplicate or late record. Keep long consecutive intervals,
including pauses over twice the target period. Compare against 1000 / nominal Hz
in ms. The [core comparison](experiment-plan.md#analysis-and-completion) uses 52 Hz.

## Line budget

8N1 uses 10 wire bits per byte including start and stop. Each frame
takes 480 bits, or 4.167 ms at 115200 baud. With data frames alone:

| Rate assumption | Bytes/s | Line occupancy |
| --- | ---: | ---: |
| 52 Hz nominal | 2,496 | 21.67% |
| 55.25 Hz for sizing | 2,652 | 23.02% |
| 104 Hz for sizing | 4,992 | 43.33% |

The 1,656 [Day 4 text records](../results/day4/README.md) averaged
75.36 bytes including CRLF. At 52 Hz that would occupy 34.02% of the
line. These are serialization estimates. They exclude pauses, software
latency, control traffic and USB buffering.

## Offline acceptance

Run from the repository root with Python 3.12 or later.

```sh
python3 tests/uart_vectors.py
```

The [fixture checker](../tests/uart_vectors.py) regenerates every byte
in memory, compares the checked-in files and checks the literal golden
frame. A separate bitwise calculation verifies the CRC. To export copies,
pass `--export` and a new directory. Existing directories are refused.

In [cases.json](../tests/fixtures/uart_v1/cases.json) each key names a
synthetic `.bin` file. Offsets are zero-based. `frames` lists
`[offset, seq]` for every structurally valid frame, including duplicates.
`bad_header`, `bad_crc` and `incomplete` list rejected or unfinished
candidate offsets. Missing lists are empty. Each `chunks` entry gives
successive read sizes for the [streaming tests](../tests/test_decoder.py).
The fixture checker only checks chunk lengths. `events` labels the sequence
history and `eligible_us` lists `[later_offset, delta_us]` for timing cases.

| Fixture | Expected observation |
| --- | --- |
| `valid` | One golden frame. Splits include sync and CRC boundaries. |
| `joined` | Two frames in 96 bytes, sequences 42 and 43. |
| `truncated` | Only 31 bytes. No sample at end of input. |
| `cut_then_good` | First CRC fails. Recover sequence 43 at offset 31. |
| `bad_crc`, `bad_then_good` | Bit 0 at offset 22 flipped. Reject 42, accept 43 if present. |
| `bad_length` | Reject length `FFFF` before CRC. Recover at offset 48. |
| `noise` | Keep the overlapping sync prefix. Accept at offset 3. |
| `embedded_sync` | Ignore literal sync inside ax. Accept both frames. |
| `sequence` | Gap, duplicate and late arrival. Keep the final 50,000 µs pause. |
| `wrap` | Same boot, normal uint32 rollover. Keep 19,231 µs. |
| `reboot` | Different boot. Only the second and third frames form a pair. |
| `time_back` | Forward sequence with decreasing time. No eligible interval. |
