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

## Files in each run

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
