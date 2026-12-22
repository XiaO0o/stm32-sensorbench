# Python UART receiver

The receiver accepts [UART v1 IMU data frames](../docs/uart-protocol.md).
File replay and serial input share one decoder. The checked-in fixtures
are synthetic. The Day 4 text firmware cannot produce these binary frames.

## Reproduce the offline run

From the repository root on macOS or Linux, use a dedicated Python 3.12
environment outside the repository. The commands below create a new
environment beside the checkout. If you already have one, activate it
instead. Keep it separate from Zephyr.

```sh
python3.12 -m venv ../.venv-host
source ../.venv-host/bin/activate
python -m pip install -r host/requirements.txt
python -m pip check
python tests/uart_vectors.py
python -m pytest -q
python -m host.capture --replay tests/fixtures/uart_v1/sequence.bin --synthetic --out captures/sequence
python -m host.plot captures/sequence
```

Choose a new output directory on each capture. The directory name is the
run ID. The example yields seven records and two usable intervals.
See the [offline report](../results/day6/README.md) for the expected plot.
The requirements file pins the four direct dependencies only.

## Control check

Use a freshly reset [control build](../firmware/imu_stream/README.md#binary-control).
Choose the matching variant, a new directory and the enumerated port
(the macOS path below is an example). The first command sends requests
to the board. Omit the port for a read-only replay.

```sh
python -m host.check_control --variant A --port /dev/cu.usbmodem11303 --run captures/control-a
python -m host.check_control --variant A --run captures/control-a
```

The [check](check_control.py) records separate TX and RX files for each
connection and saves verified snapshots to `summary.json`. It tests
unknown, corrupt, partial and repeated requests, allows 250 ms to check
idle silence and stream progress, closes the port while running, waits
500 ms and reopens it with the board powered. Each command has a one-second
reply deadline with a 20 ms serial read timeout. The final STOP and STATUS
should leave the board idle. If interrupted, query STATUS or reset before
repeating the check. Retain the failed run.

Only count bytes from the matching STATUS on each connection. A complete
window must have consecutive samples, matching device counters and no
extra bytes. Report excluded prefix lengths separately. A replay can
check the bytes but cannot prove the elapsed host wait or physical port
closure. The ordinary `host.capture` path remains data-only.

## Timed trial

Start with an idle [benchmark build](../firmware/imu_stream/README.md#timed-comparison).
Match the image path to the verified flash operation. The recorder checks
the local build configuration and the reported variant. It does not read
back flash. The port below is an example. Enumerate it again after reset.

```sh
python -m serial.tools.list_ports -v
python -m host.trial --variant A --load normal --order 1 --image ../../work/day10/a/zephyr/zephyr.bin --port /dev/cu.usbmodem1303 --out captures/01-a-normal
python -m host.trial --replay captures/01-a-normal --out captures/replay-01
```

The host listens for 66 s to leave about one second of margin after
warm-up and measurement. The MCU determines membership. Use a fresh output
directory for each attempt. `run.json` records the conditions, image and
source hashes, start time and completion state. Keep failed attempts.
Preserve both raw directions. The replay checks their hashes, regenerates
`samples.csv` for the measurement window and writes `summary.json` with
timing, snapshots, injection events and error counts. Compare both
outputs with the originals. CRC errors cover the whole stream between
the start reply and the report because a damaged timestamp is unreliable.

## Rate and stability trials

Use the [queued stability image](../firmware/imu_stream/README.md#queued-stability-build).
After programming, enumerate the port again and match it to the ST-LINK
probe. From the repository root with the host environment active, adapt
the image and port to the verified setup. The commands below illustrate
one trial and a board-free replay.

```sh
python -m host.trial --variant B --load normal --stability-hz 26 --order 1 --image ../../work/day11/stability/zephyr/zephyr.bin --port /dev/cu.usbmodem1303 --out captures/01-b-26hz
python -m host.trial --replay captures/01-b-26hz --out captures/check-26hz
```

Use 104 Hz for order 2 and 52 Hz for order 3, with new directories each
time. The stability flag selects both the command and the duration.
26 and 104 Hz use 600 s. The 52 Hz stability window lasts 1,800 s.
Without this flag the original benchmark uses 52 Hz for 60 s and
requires its original build configuration. Keep the host awake, the port
exclusive and the board still. The host listens for the 5 s warm-up,
measurement and a 3 s guard for long runs. Progress messages use the
first received sample as a reference. Only the board defines the window.

Check the final IDLE status, actual control register values, counters
and replayed files before the next run. For accepted long runs,
`summary.json` lists pauses and sequence anomalies at the detecting
sample's MCU timestamp. CRC rejection offsets cover the data stream
including warm-up and guard. Counter totals alone do not locate errors
in time. A changed boot ID invalidates a run. Retain interrupted attempts
and restart from a known idle state in a fresh directory.

For a board-free replay of the complete series, use a new directory.

```sh
python -m host.stability results/day11/runs --out captures/stability
```

This validates the three profiles against the raw traces, regenerates
the [hardware results](../results/day11/README.md) and produces
`runs.csv`, `windows.csv`, `stability.png` and `stability.svg`. A 10 s
window without eligible intervals has blank error fields. Replaying
the original 52 Hz comparison uses the separate command below.

## Compare the recorded runs

From the Git root, choose a new output path. This command only reads
recorded data. It checks both trace hashes per run, regenerates and
compares the CSV and JSON, then verifies the planned order and firmware
consistency. It accepts either the original CSV or its gzip archive.

```sh
python -m host.compare results/day10/runs --out captures/comparison
```

The output includes per-run metrics, condition medians, injection
timestamps and figures. See the [experiment report](../results/day10/README.md)
for measurement windows, build details and limits.

## Files in each data-only run

| File | Purpose |
| --- | --- |
| `raw.bin` | Bytes written and flushed before decoding, including noise and damaged frames. |
| `samples.csv` | One row per CRC-valid frame in arrival order, including duplicate and late samples. |
| `errors.csv` | Zero-based offsets in the raw file and rejection reasons. |
| `summary.json` | Input kind, source name, run ID, protocol, completion and counts. |
| `timing.png`, `timing.svg` | The plot command exports a 300 dpi PNG and a scalable vector figure for reports. |

Both panels use the arrival index of each CRC-valid record. The top panel
shows the receiver classification. For up to eight records, it also shows
each sequence number. Longer runs use short vertical marks in each event
row. The bottom panel places each eligible interval under its later record.
Crosses below the axis mark excluded pairs. The dashed line is the 52 Hz
reference period, T = 1000/52 ms. The dotted line marks 2T. Diamonds mark
intervals strictly longer than 2T. The plot does not infer the rate from
the data or interpolate excluded intervals.

The CSV preserves the unsigned boot ID, sequence and MCU microsecond
timestamp as decimal integers. Acceleration is in m/s² and angular
velocity in rad/s, in native XYZ order. A blank `dt_us` means no eligible
interval. The first sample has no predecessor. Every subsequent pair
increments either `eligible` or `excluded`. A forward gap increments
`missing_seq` when observed. A late arrival does not undo that event.
Do not add sequence gaps to CRC errors or infer a cause from a gap.

The [decoder](decoder.py) searches for sync, checks the fixed header and
waits for a full 48 bytes before verifying the CRC. A failed check
advances one byte. Success consumes the entire frame. At most 47 bytes
carry over between reads. A final sync prefix, even a lone A5, is
recorded as incomplete when the input ends. Other unsynchronized bytes
remain in the raw file. The [timeline](timing.py) applies the
[sequence rules](../docs/uart-protocol.md#sequence-classification).

## Serial input

Use `python -m host.capture --help` for options. For a binary sender,
replace `--replay` and its file with `--port` and an enumerated device
path, omit `--synthetic` and set a positive `--seconds` value. The
receiver opens 115200 8N1 with no flow control. The host deadline limits
recording duration, subject to read timeout and scheduling. It does not
define the MCU measurement window. A read timeout preserves buffered
bytes. Start a new run on reconnect.

Completion indicates that input ended normally. Check frame and error
counts even on a completed run. A serial read failure or interruption
during capture retains the bytes received so far and marks the run
incomplete. The recorder does not establish sample freshness, send
commands, or select a hardware experiment window. The [hardware report](../results/day7/README.md)
includes a physical UART capture and reproducible CSV checks.
