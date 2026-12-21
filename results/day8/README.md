# Queued IMU transmission on hardware · December 20, 2026

The [B sender](../../firmware/imu_stream/README.md#queued-transmission) delivered
828 consecutive CRC-valid frames in normal operation. A separate
[overload run](stress/README.md) filled all four queue slots. The producer
continued sampling and retained the oldest four frames in each batch.
These are functional checks for [Issue #11](https://github.com/XiaO0o/stm32-sensorbench/issues/11).
The [12 controlled A/B trials](../../docs/experiment-plan.md) are still pending.

![All 32 sequence positions received in normal B. Under overload four received frames alternate with four missing positions. The lower panel shows boot totals.](queue.png)

**Figure 1. Serial observations and board counters have different time windows.**
Panel (a) starts at sequence 908 for normal B and 1032 for overload. Each
cross marks a missing number between received frames. Panel (b) normalizes
each bar to the total offers since that boot, including time outside the
recording. Counts come from the MCU, independently of the sequence trace.

## Normal B

The [15 s recording](normal/summary.json) contains 39,755 [raw bytes](normal/raw.bin).
The first valid frame starts at offset 10. The last byte at offset 39,754
is an incomplete sync prefix (`A5`). Both boundaries are preserved. The
ten leading bytes have no assigned origin.

| Observation | Value |
| --- | ---: |
| Boot ID | 1539691378 |
| Sequence range | 908–1735 |
| MCU timestamps | 16,435,733–31,402,833 µs |
| Missing numbers, bad headers, CRC failures | 0, 0, 0 |
| Eligible and excluded pairs | 827 and 0 |
| Mean interval | 18.09807 ms |
| Observed fetch rate | 827 / 14.9671 s = 55.25452 Hz |
| Absolute error from 1000/52 ms, P95 and maximum | 1.93077 ms for both |
| Intervals above 2000/52 ms | 0 |

There were 277 intervals at 17.3 ms and 550 at 18.5 ms. The P95 uses
linear interpolation. These timestamps measure completed fetches. They
cannot establish whether the sensor overwrote an update between reads.

After closing the port, we briefly halted the MCU, read the
[RAM snapshot](normal/post-capture.txt) and resumed it. The normal ELF
locates `stats` at 0x20000388. Reads, accepted frames and completed sends
each totaled 2,083. Read errors, conversion errors, drops, final-flag
timeouts and recovery attempts were all zero. The buffered count and peak
were both zero. Zephyr can copy directly into a blocked receiver's buffer
without occupying a slot. The [queue test](../../tests/imu_frame/src/queue.c)
exercises this case. These counters do not measure delivery latency.

## Build and resource costs

The [builds](../../firmware/imu_stream/README.md#build-and-check) share the
[pinned Zephyr v4.5.0 workspace](../../docs/bring-up.md#build-inputs),
SDK 1.0.1 and ST sensor module `ce795a9b0de623022c17d2ff394587c024aec850`.
The generated devicetrees matched. Both IMU channels use nominal 52 Hz,
±4 g and ±500 degrees/s with native XYZ axes. All images use UART v1 at
115200 8N1. Acquisition runs at priority 0. B's sender runs at priority 1.

| Build | Flash (B) | RAM (B) | BIN SHA-256 |
| --- | ---: | ---: | --- |
| A | 25,020 | 6,920 | `4040bf540cc9d9b14e2c915af4a21dd74b5a924cab545429492dbb20a250235d` |
| B | 25,696 | 8,320 | `1d6d9067333d4a13b7a83fe8f4ffee17501b7173a720c3da64da8be06f4be27e` |
| B overload | 25,752 | 8,336 | `9055987625887e375d2c72da1a07a9f2ea3e358c898d8fe0bfad50b897cb97c1` |

A matched the [Day 7](../day7/README.md) BIN and HEX byte for byte. Each
B image matched its independent rebuild. Normal B adds 676 B of Flash
and 1,400 B of linked RAM. The ELF assigns 1,024 B to the sender stack,
128 B to the thread object, 192 B to frame storage, 40 B to the queue
object and 12 B to counters. The remaining 4 B are unattributed.
Runtime stack high-water marks were not measured.

## Reproduce the checks

Verify the Day 8 firmware manifest and rebuild the original images at
[revision af63792](https://github.com/XiaO0o/stm32-sensorbench/tree/af63792a17d17a0a6bc0a827f82edb347f5f2e87).
Later revisions add optional UART control. The capture replay below
also works with the newer host decoder.

From the repository root in the [host environment](../../host/README.md),
use a new replay directory. The [checker](check.py) verifies the
[normal](normal/SHA256SUMS) and [overload](stress/SHA256SUMS) raw and CSV
hashes, timing eligibility, retention order and both recorded RAM snapshots.
It writes Figure 1 as PNG and SVG. The checks target these two recordings.

```sh
# At af63792 only
shasum -a 256 -c results/day8/firmware.sha256

# Replay from either revision
python -m host.capture --replay results/day8/normal/raw.bin --out captures/day8/normal
python -m host.capture --replay results/day8/stress/raw.bin --out captures/day8/stress
python results/day8/check.py captures/day8
```

For a fresh hardware check, build both B variants in separate directories.
We used a B-U585I-IOT02A, STM32U585 rev W and ST-LINK V3J8M3 on CN8 via
a USB hub. Use the [macOS CLI path](../../docs/bring-up.md#macos-swd-identification-on-2026-12-18)
in `cli` from the outer workspace. Each write replaces the installed program.
Test the overload image first using `day8-imu-stress` in place of
`day8-imu-b` below. Complete its capture and inspection before flashing B.
Both writes erased sectors 0–3, verified under reset and reset the MCU.

```sh
"$cli" -c port=SWD mode=UR freq=1000 -w work/day8-imu-b/zephyr/zephyr.bin 0x08000000 incremental -v -rst
```

From the Git root enumerate the port again, then use its actual name
and a fresh output directory for each capture. This example uses the
port observed on the test Mac.

```sh
python -m serial.tools.list_ports -v
python -m host.capture --port /dev/cu.usbmodem11303 --seconds 15 --out captures/new-b
```

Inspect `stats` and `tx_queue.used_msgs` only after closing the serial
port. Resolve addresses from each build's ELF. Repeat the [replay and
CSV comparisons](../day7/README.md#reproduce) with the new paths.
