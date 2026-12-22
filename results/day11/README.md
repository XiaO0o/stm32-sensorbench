# Queued IMU sampling at three output data rates

[Issue #17](https://github.com/XiaO0o/stm32-sensorbench/issues/17) extends the
[52 Hz comparison](../day10/README.md) to two additional sensor settings
and a longer run at the reference rate. The [plan](../../docs/experiment-plan.md#rate-and-stability-extension)
specifies one run per setting. All three use the queued sender without
injected delays.

**The queued build delivered 99,465 unique samples in a continuous
30-minute measurement at the 52 Hz setting.** Its measured rate was
55.258 Hz. Each of the 180 consecutive 10 s windows contained either
552 or 553 samples. The board reported no queue drops or send timeouts.

![Acquisition intervals and unique samples per ten seconds at three rates](stability.png)

**(a)** Each blue stem gives the percentage of eligible intervals with
that exact duration. The orange dashed line marks the nominal period.
**(b)** Each dot counts unique samples in one non-overlapping 10 s
window, plotted at its midpoint. Each row has its own scales. The
right-hand vertical axes are expanded to show single-sample differences.
[Vector figure](stability.svg) · [Run metrics](runs.csv) · [All 300 windows](windows.csv)

## Hardware results

The three runs completed on December 21, 2026 (Ottawa) with boot ID
`1872307825`. Each start passed its register checks. The board returned
to IDLE between runs. No retries or resets were observed. Counts below
exclude warm-up, guard samples and control traffic.

| Run | Seconds | CTRL1_XL / CTRL2_G | Reads | Unique deliveries | Read rate (Hz) | Delivery rate (Hz) |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| [26 Hz](runs/01-b-26hz) | 600 | 0x28 / 0x24 | 16,577 | 16,577 | 27.628 | 27.628 |
| [104 Hz](runs/02-b-104hz) | 600 | 0x48 / 0x44 | 66,313 | 66,313 | 110.522 | 110.522 |
| [52 Hz](runs/03-b-52hz) | 1,800 | 0x38 / 0x34 | 99,465 | 99,465 | 55.258 | 55.258 |

| Setting | Eligible | Excluded | P95 error (ms) | Max error (ms) | Above 2T | Peak queue | Samples per 10 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 26 Hz | 16,576 | 0 | 3.162 | 3.162 | 0 | 0 / 4 | 276–277 |
| 104 Hz | 66,312 | 0 | 0.715 | 0.715 | 0 | 0 / 4 | 1,105–1,106 |
| 52 Hz | 99,464 | 0 | 1.931 | 1.931 | 0 | 0 / 4 | 552–553 |

Across 3,000 measured seconds the host received 182,355 unique frames.
All 182,352 within-run intervals were eligible. Each run had zero read
failures, conversion failures, queue drops, transmit timeouts, missing
sequence numbers and duplicates. The raw data streams had zero CRC
failures and zero unparsed bytes. There were no anomaly timestamps to
report. The final STATUS showed 183,744 reads and sends for the boot,
including 1,389 frames outside the three measurement windows.

### What the measurements show

- Measured rates were 6.26–6.27% above nominal at all three settings.
  The 52 Hz result is close to the [Day 10](../day10/README.md) normal B
  median of 55.250 Hz. The [earlier frequency check](../day7/README.md)
  suggests a sensor clock contribution. This test did not independently
  calibrate the sensor or MCU clock. Keep the configured rate as the
  timing reference.
- Each run had two distinct measured intervals separated by 1.2 ms.
  In the 52 Hz run, 33,420 intervals lasted 17.3 ms and 66,044 lasted
  18.5 ms. The larger absolute error occurred in more than 5% of
  observations in each run, so P95 equaled the maximum. These are fetch
  timestamps, including polling and bus effects. They cannot isolate
  sensor jitter.
- At the highest rate, data frames alone occupied an estimated 46.05%
  of the line using 110.522 frames/s × 48 bytes × 10 bits / 115200 bits/s.
  This is a serialization estimate. The experiment did not measure CPU
  load, latency at the host or the maximum sustainable rate.

The evidence covers three separate windows on one board and one boot.
Only the last window lasted 30 minutes. A continuous sequence cannot
exclude sensor updates missed before a fetch. Longer operation, different
boards, injected stalls at these rates and power interruptions remain
untested in this series.

## Method

A stationary B-U585I-IOT02A runs Zephyr v4.5.0 with the ISM330DHCX
connected to I2C2. The producer checks both ready flags, fetches the
six axes and timestamps each successful fetch on the MCU. The ranges
are ±4 g and ±500 °/s. A four-frame queue connects the priority-0 producer
to a priority-1 UART sender. Full queues reject the newest sample.
The 48-byte data frames travel over USART1 at 115200 8N1 through ST-LINK.

The recorder starts a new session for each setting. Before acknowledging
a timed start, the device sets both output data rates and reads back
CTRL1_XL and CTRL2_G. The two registers and window duration are carried
in the [final report](../../docs/uart-protocol.md#queued-stability-runs).
The measured window is half-open and starts after 5 s of warm-up.
The host listens for an additional 3 s to allow for clock drift, then
sends STOP. The board drains pending frames before returning the counters.
Warm-up and guard data remain in the raw traces and boot totals.

### Timing and loss accounting

Use the nominal period T = 1000 / configured Hz in milliseconds.
Only consecutive CRC-valid samples within one window and one boot can
form an interval. A long interval counts as a pause if Δt > 2T.
Compute P95 by linear interpolation at zero-based rank 0.95 × (n − 1)
in the sorted absolute errors |Δt − T|. The first sample has no predecessor.
The effective read rate uses the MCU's successful reads. The delivered
rate uses unique valid sequence numbers. Both use the full measured duration.

Anomalies in the decoded data are timestamped at the detecting sample.
A sequence gap cannot by itself locate a loss. CRC failures are recorded
by byte offset across the data stream because their timestamps cannot
be trusted. Board counters do not reveal individual error times. A reset
or an incomplete report invalidates an attempt. Never join partial runs.

### Interpreting queue depth

The window peak counts occupied slots after measured enqueue attempts.
A waiting sender can accept a frame directly, so the peak can be zero
even while data is flowing. STATUS returns the peak since boot, including
warm-up and guard intervals. The 104 Hz run ended with a boot-wide peak
of one and a measured peak of zero. Neither value measures the age of a
frame at the host.

## Offline reproduction

From the repository root in the [Python environment](../../host/README.md#reproduce-the-offline-run),
check all 15 archived files, then regenerate the two tables and the
PNG and SVG figure. Use a new output directory. No serial port is needed.

```sh
(cd results/day11 && shasum -a 256 -c SHA256SUMS)
python -m host.stability results/day11/runs --out captures/stability
cmp results/day11/runs.csv captures/stability/runs.csv
cmp results/day11/windows.csv captures/stability/windows.csv
```

The [analysis](../../host/stability.py) validates raw trace hashes,
reconstructs each summary and CSV, checks the common firmware inputs
and profile order, and reconciles the 10 s counts with the complete
run. Each interval belongs to the bin of its later sample. A bin
boundary does not break sequence adjacency. Whole-run percentiles use
all eligible intervals directly.

### Checking one recording

Each folder under [runs](runs) contains the original host requests
(`tx.bin`), all device bytes (`rx.bin`), acquisition metadata and build
hashes (`run.json`), snapshots and metrics (`summary.json`) and a lossless
table of measured samples (`samples.csv.gz`). To reproduce a single run
without hardware, activate the [host environment](../../host/README.md#reproduce-the-offline-run)
at the repository root and choose a fresh output path.

```sh
python -m host.trial --replay results/day11/runs/01-b-26hz --out captures/check-26hz
cmp results/day11/runs/01-b-26hz/summary.json captures/check-26hz/summary.json
gzip -dc results/day11/runs/01-b-26hz/samples.csv.gz | cmp - captures/check-26hz/samples.csv
```

## Reproduce on hardware

Use the [pinned environment](../../docs/bring-up.md#build-inputs) with
Zephyr commit `41d10b59730406bbab4ca9f1fbbe9e96aafb4966` and SDK 1.0.1.
Build the [queued stability image](../../firmware/imu_stream/README.md#queued-stability-build)
from the revision containing this report. The source baseline before
local changes was [4118931](https://github.com/XiaO0o/stm32-sensorbench/commit/4118931ec0d29ccc1472de27afd7f0e25a9a2dff).
Check the target and generated configuration before programming. The
measured build uses 28,708 bytes of flash and 9,488 bytes of linked RAM.
Its BIN SHA-256 is `3a1b535aceb910d633bf992795eae3ad890d8d0387988515c146c21e96f8e7f4`.

Programming replaces the installed application. With a single matching
board on CN8, set `cli` to the [programmer executable](../../docs/bring-up.md#macos-swd-identification-on-2026-12-18).
The example uses the outer workspace and the build path from the firmware
guide. The test Mac used STM32CubeProgrammer 2.24.0 and ST-LINK V3J8M3.

```sh
"$cli" -c port=SWD mode=UR freq=1000 -w work/day11/stability/zephyr/zephyr.bin 0x08000000 incremental -v -rst
```

Confirm successful verification and reset. With the [host environment](../../host/README.md#reproduce-the-offline-run)
active in the Git root, enumerate the port and follow the
[trial procedure](../../host/README.md#rate-and-stability-trials).
Substitute the actual port and image path. Use a fresh output directory
each time and keep the host awake. Recheck the saved bytes after each
run before moving on.

```sh
python -m serial.tools.list_ports -v
python -m host.trial --variant B --load normal --stability-hz 26 --order 1 --image ../../work/day11/stability/zephyr/zephyr.bin --port /dev/cu.usbmodem1303 --out captures/01-b-26hz
python -m host.trial --variant B --load normal --stability-hz 104 --order 2 --image ../../work/day11/stability/zephyr/zephyr.bin --port /dev/cu.usbmodem1303 --out captures/02-b-104hz
python -m host.trial --variant B --load normal --stability-hz 52 --order 3 --image ../../work/day11/stability/zephyr/zephyr.bin --port /dev/cu.usbmodem1303 --out captures/03-b-52hz
```
