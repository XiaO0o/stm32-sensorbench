# Offline UART receiver checks

The [reproduction steps](../../host/README.md#reproduce-the-offline-run)
use the [Day 5 fixtures](../../tests/fixtures/uart_v1/cases.json).
All inputs here are synthetic. No physical UART or sensor was measured.

## Synthetic file replay

The [sequence fixture](../../tests/fixtures/uart_v1/sequence.bin) contains
336 bytes. All seven frames passed CRC. The saved bytes matched the input.
Two of the six adjacent pairs qualify for timing.

![Arrival order 42, 43, 45, 45, 44, 46, 47. Only arrivals 2 and 7 end eligible intervals.](timing.png)

**Figure 1. Receiver events and acquisition timing in synthetic replay.**
Both panels use arrival order. Panel (a) shows the sequence number and
receiver event for each frame. Panel (b) aligns each interval with the
later frame. Crosses below the axis mark excluded pairs. The dashed and
dotted lines mark the nominal period T = 1000/52 ms and 2T. The diamond
at arrival 7 marks a 50 ms interval above 2T.

| Sequence in arrival order | Event | Eligible interval |
| --- | --- | ---: |
| 42 | First record | — |
| 43 | Consecutive | 19.231 ms |
| 45 | Gap of one | — |
| 45 | Duplicate | — |
| 44 | Late arrival | — |
| 46 | Forward progress after a late record | — |
| 47 | Consecutive with a long pause | 50.000 ms |

Sequence 46 follows 45 in the forward history, but the adjacent record
is late. Skipping this interval avoids bridging records. The last pair
is consecutive, so its long interval must remain visible.

### Figure design

The aligned panels follow the timing diagrams in
[Wang et al., RTSS 2025, Fig. 1](https://lup.lub.lu.se/search/files/235446236/964200a096.pdf#page=3).
The event rows adapt the reception marks in
[Zhu et al., NSDI 2010, Fig. 1](https://www.usenix.org/legacy/events/nsdi10/tech/full_papers/zhu.pdf#page=2).
The separation of sequence labels from arrival order follows the packet
schedule in [Song et al., SIGCOMM 2023, Fig. 5](https://www.comp.nus.edu.sg/~chanmc/papers-by-year/2023-conwave.pdf#page=3).
The [plotting code](../../host/plot.py) uses only SensorBench data.

## Verification on macOS arm64

Python 3.12.16 with the [pinned direct dependencies](../../host/requirements.txt)
passed 40 pytest cases with zero failures. Both `pytest -q` and
`python -m pytest -q` were checked. The initial standalone pytest run
could not import the host package. [pytest.ini](../../pytest.ini) now
includes the repository root.

- [Decoder tests](../../tests/test_decoder.py) cover all 13 inputs,
  11 prescribed chunk plans, byte-at-a-time reads and all 1,300
  single split positions across the inputs. Additional checks include
  47 truncated prefixes, 384 single-bit mutations followed by a good
  frame, clock discontinuities and an ambiguous sequence step.
- [Capture tests](../../tests/test_capture.py) verify raw bytes, CSV
  units, the 64-bit timestamp, error offsets, event labels, interval
  counts, output protection, interrupted input and pySerial loopback.
  Replaying a 9,600-byte stream reproduced both CSV files byte for byte.
  Plot checks cover arrival order, excluded pairs, a pause above 2T,
  dense duplicate records, incomplete input and vector export.
- A separate local pseudo-terminal check sent `cut_then_good.bin`
  followed by `truncated.bin` in chunks of 1, 31 and 78 bytes with
  140 ms pauses. The 100 ms read timeout preserved fragments. The
  receiver saved all 110 bytes, reported a CRC failure at offset 0,
  recovered sequence 43 at offset 31 and reported an incomplete frame
  at offset 79. This manual check is outside the pytest count.
