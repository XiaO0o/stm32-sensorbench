# SensorBench

**Can an STM32 keep sampling a six-axis IMU while its UART sender sleeps?**
SensorBench compares a synchronous loop with two Zephyr threads connected
by a four-frame queue. It records MCU timestamps, preserves the raw UART
stream and replays each trial in Python.

In [12 hardware trials](results/day10/README.md) at a nominal 52 Hz,
the sender waited 40 ms after every 100 successful data frames in the
delayed condition. The synchronous loop had **32 acquisition intervals
over 38.46 ms per minute**. The queued build had **zero** and used
1,400 more bytes of linked RAM. Its P95 absolute interval error was
0.600 ms higher under both loads.

![Acquisition intervals around each injected sender wait](results/day10/events.png)

Offset 0 marks the sample that triggered the wait. At +1, the median
interval was 44.80 ms for the synchronous loop and 18.49 ms for the
queued build. Each of the 99 waits in the queued build contained two
new acquisition timestamps. This measures sampling on the board.
End-to-end latency remains unmeasured.

## Rate and stability checks

With no injected stalls, the queued build delivered **99,465 samples
in 30 continuous minutes** at the nominal 52 Hz setting. Separate
10-minute runs at 26 and 104 Hz delivered 16,577 and 66,313 samples.
All three runs used one stationary board. Measured rates were about
6.3% above nominal. No resets, queue drops or CRC errors were observed.
The [stability report](results/day11/README.md) includes register
readbacks, interval distributions and counts for each 10 s window.

## Replay the experiment

From the repository root with the [Python 3.12 environment](host/README.md#reproduce-the-offline-run)
active, choose a fresh output directory. No board is needed for replay.

```sh
python -m host.compare results/day10/runs --out captures/comparison
```

The command checks the raw recordings against the saved summaries and
sample tables, then regenerates [per-run metrics](results/day10/runs.csv),
[condition medians](results/day10/medians.csv), [wait timestamps](results/day10/waits.csv)
and [comparison figures](results/day10/README.md). For a hardware rerun,
see the [build and measurement procedure](results/day10/README.md#reproduction-on-hardware)
and [experiment plan](docs/experiment-plan.md).

Replay the separate multi-rate tests with
`python -m host.stability results/day11/runs --out captures/stability`.

## Hardware and protocol checks

The [synchronous sender](results/day7/README.md) and
[queued sender](results/day8/README.md) each delivered 828 consecutive
CRC-valid frames in separate functional checks. A deliberate
[queue overload](results/day8/stress/README.md) verified drop-newest
behavior. Replay reproduced both CSV files for each recording.
In the [control tests](results/day9/README.md), both builds handled
START, STOP, STATUS and unknown commands, preserved the sample sequence
across stops and kept sampling while the host reopened the serial port.

The B-U585I-IOT02A
booted Zephyr v4.5.0 and printed Hello World at 115200 8N1. The
[IMU diagnostic](firmware/imu_id/src/main.c) then read `0x6B` from the
ISM330DHCX `WHO_AM_I` register over I2C2. The [six-axis firmware](firmware/imu_sample/README.md)
captured three [10-second motion windows](results/day4/README.md).
The MCU observed about 55.25 Hz with both channels configured for 52 Hz.
The sensor's frequency correction gives a similar estimate. Both
builds use the nominal 52 Hz period as the timing reference.

The [UART v1 specification](docs/uart-protocol.md) defines a 48-byte
data frame. Verify the [synthetic fixtures](tests/fixtures/uart_v1/cases.json)
offline with `python3 tests/uart_vectors.py` from the repository root.
The [Python receiver](host/README.md) now decodes fragmented input,
saves raw bytes and exports CSV. The [offline report](results/day6/README.md)
shows how it handles a gap, a duplicate and a late record.

The earlier bring-up images passed programming verification. In a separate
[SWD comparison](docs/bring-up.md#imu-readback-comparison), the diagnostic
matched the readback under reset. Hot Plug returned inconsistent data
at the same 1000 kHz clock. The ID matched on both boots.
See the [build steps and evidence](docs/bring-up.md) and
[bring-up checklist](https://github.com/XiaO0o/stm32-sensorbench/issues/1).

## Data path

```text
ISM330DHCX (3-axis acceleration + 3-axis angular velocity)
    | I2C2, fresh samples only
    v
STM32U585AI on ST B-U585I-IOT02A (C, Zephyr RTOS)
    | timestamp and number each sample on the board
    | A: send in the acquisition thread
    | B: enqueue without waiting -> dedicated sender thread
    v
USART1 -> ST-LINK virtual COM port -> CN8 USB (115200 8N1)
    |
    v
Python host -> raw capture -> CRC validation -> CSV -> timing plots
```

The [control check](host/README.md#control-check) sends binary `START`, `STOP`
and `STATUS` requests over the same link to a control build. Debug text
must stay off the binary stream. The six-axis firmware uses Zephyr's sensor driver.
Project work covers acquisition, the two transmit paths, framing, error
counters, Python decoding and automated tests. The host tools use
pyserial, pytest, NumPy and Matplotlib.

## Scope

The tests cover one stationary B-U585I-IOT02A. Only the 52 Hz comparison
injected software delays in the sender. Both builds delivered every
numbered sample in the measured windows.
The sequence counter starts after a fresh read, so it cannot reveal sensor
updates overwritten between reads. A longer stall can fill the queue.
When full, B drops the newest sample and increments a counter.

The [engineering log](docs/progress.md) is in Chinese. [Contributor guidance](AGENTS.md)
describes the daily workflow.
