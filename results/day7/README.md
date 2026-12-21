# Firmware A on hardware · December 20, 2026

The [synchronous sender](../../firmware/imu_stream/README.md) delivered
**828 consecutive CRC-valid frames** over 14.9665 seconds of MCU time.
This is a functional check for [Issue #9](https://github.com/XiaO0o/stm32-sensorbench/issues/9).
It covers one boot with no injected delay. The [12 comparison runs](../../docs/experiment-plan.md)
remain pending.

![First 48 MCU intervals and counts for all 827 intervals. The 52 Hz reference is above both measured levels.](intervals.png)

**Figure 1. MCU time between completed fetches.** Panel (a) starts with
sequence 941 to 942. Panel (b) uses all adjacent pairs, with 691 at 17.9 ms
and 136 at 19.1 ms. Both panels use the same vertical scale. The dashed
line marks the nominal period. Polling and I2C latency contribute to these
timestamps. No sensor interrupt edges were timed.

## Capture and replay

| Observation | Result |
| --- | --- |
| [Serial capture](summary.json) | 15 s requested, 39,745 [raw bytes](raw.bin), 115200 8N1 |
| Boot ID and sequence range | 1921926417, 941–1768 inclusive |
| First and last MCU timestamps | 17,032,433 and 31,998,933 µs |
| Missing sequence numbers, bad headers, CRC failures | 0, 0, 0 |
| Incomplete candidates | 1 trailing byte at offset 39,744 |
| Eligible and excluded intervals | 827 and 0 |
| Mean interval and observed fetch frequency | 18.09734 ms and 55.25674 Hz |
| Absolute error from 1000/52 ms, P95 and maximum | 1.33077 ms for both, linear percentile interpolation |
| Intervals longer than 2000/52 ms | 0 |

Each complete frame occupied exactly 48 bytes. A final `A5` sync prefix
remains in the file. There are too few bytes to check its CRC or infer a
missing sequence number. The decoder reported it in `errors.csv`.
Replay reproduced the entire byte stream and both original CSV files
byte for byte. The checksums below preserve that comparison.

Use the **827 intervals** between the 828 samples to compute frequency,
`827 / 14.9665`. This is 6.26% above the nominal setting and close to
the [Day 4 text run](../day4/README.md). The IMU's `INTERNAL_FREQ_FINE`
byte was `0x28` (+40). The [ST estimate, section 9.52](https://www.st.com/resource/en/datasheet/ism330dhcx.pdf#page=79)
is `6667 × (1 + 0.0015 × 40) / 128 = 55.21109 Hz`. The difference of
0.046 Hz supports an oscillator contribution. Independent sensor and MCU
clock measurements would be needed to attribute the offset conclusively.
Keep the 52 Hz reference for both variants. A continuous sequence cannot
rule out sensor updates missed before a fetch.

## Startup and provenance

- The [first attempt](first-attempt.json) received zero bytes after a verified
  flash. The IMU driver reported I/O error, the I2C2 driver recorded arbitration
  loss and one pin snapshot showed SCL high and SDA low. The triggering
  event remains unknown. The first image was 24,044 bytes with SHA-256
  `d22363f2adf03a0b844aaae3534d31176fba92567a6100a1d534ad747d4ce369`.
- The revision adds one conditional startup recovery attempt. The
  [post-capture SWD snapshot](post-capture.txt) shows **zero attempts**
  on this boot. The retry path still needs hardware validation. The core
  was halted briefly after closing the serial port and then resumed.
- In this ELF, `stats` starts at `0x200002E0`. In [declaration order](../../firmware/imu_stream/src/main.c)
  the nine words decode to 0, 40, 2173, 0, 0, 2173, 0, 0, 0.
  Reads and completed sends are boot totals. They cover time outside the
  capture. No read errors, conversion errors or final-flag timeouts were
  recorded at inspection.
- B-U585I-IOT02A, STM32U585 rev W, ST-LINK V3J8M3 via a USB hub and CN8.
  ISM330DHCX on I2C2 at 0x6B, both channels at nominal 52 Hz, ±4 g and
  ±500 degrees/s, native XYZ axes. The [protocol](../../docs/uart-protocol.md)
  specifies the scale and CRC.
- SensorBench base `5606f47` plus the [exact build inputs](firmware.sha256)
  in this revision. Zephyr v4.5.0 at `41d10b5`, SDK 1.0.1 and
  [pinned modules](../../docs/bring-up.md#build-inputs) with
  `hal_st` at `ce795a9b0de623022c17d2ff394587c024aec850`.
  Two independent builds matched in BIN and HEX. Flash 25,020 B, RAM 6,920 B.
  BIN SHA-256 `4040bf540cc9d9b14e2c915af4a21dd74b5a924cab545429492dbb20a250235d`.
  CubeProgrammer 2.24.0 erased sectors 0–3, verified the programmed image
  under reset at 1000 kHz and applied a software reset.

## Reproduce

The [firmware input hashes](firmware.sha256) describe the
[original A source tree](https://github.com/XiaO0o/stm32-sensorbench/tree/4f560107d26a9b4b1dc75f1ae6dd384a548a3d42).
Run `shasum -a 256 -c results/day7/firmware.sha256` in that checkout for
source verification. Later revisions share source between A and B.

From the Git root with the [host environment](../../host/README.md) active,
choose a fresh replay directory. The checker compares the raw file and
both CSVs against the [original hashes](SHA256SUMS), checks the timing
window and generates Figure 1 as PNG and SVG in the replay directory.

```sh
python -m host.capture --replay results/day7/raw.bin --out captures/day7-replay
python results/day7/check.py captures/day7-replay
python -m host.plot captures/day7-replay
```

For a new board run using the original checkout, follow the
[Day 7 build steps](https://github.com/XiaO0o/stm32-sensorbench/blob/4f560107d26a9b4b1dc75f1ae6dd384a548a3d42/firmware/imu_stream/README.md#build-and-check).
Verify the board and binary before writing. From the outer workspace on
macOS, use the [CubeProgrammer CLI path](../../docs/bring-up.md#macos-swd-identification-on-2026-12-18)
in `cli`. This replaces the installed program.

```sh
"$cli" -c port=SWD mode=UR freq=1000 -w work/day7-imu-a-v2/zephyr/zephyr.bin 0x08000000 incremental -v -rst
```

Confirm verification and reset. From the Git root, enumerate the ST-LINK
port again and use its current name. The example shows the recorded port.
The sender starts automatically. Save each run separately. New boot IDs,
sequence ranges and capture boundaries will differ.

```sh
python -m serial.tools.list_ports -v
python -m host.capture --port /dev/cu.usbmodem11303 --seconds 15 --out captures/sync-a-v2
python -m host.capture --replay captures/sync-a-v2/raw.bin --out captures/sync-a-replay
cmp captures/sync-a-v2/raw.bin captures/sync-a-replay/raw.bin
cmp captures/sync-a-v2/samples.csv captures/sync-a-replay/samples.csv
cmp captures/sync-a-v2/errors.csv captures/sync-a-replay/errors.csv
```
