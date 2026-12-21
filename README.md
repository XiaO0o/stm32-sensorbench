# SensorBench

**How much does a UART stall disturb six-axis sampling on an STM32?**
SensorBench will compare two ways to send the same IMU data at 52 Hz and
measure the timing and data loss trade-offs on a real board.

**Status — both transmit paths and serial controls verified on hardware.**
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
The sensor's frequency correction gives a similar estimate. The A/B
comparison is pending.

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

## What the comparison will show

At 52 Hz the nominal period is 19.23 ms. A 40 ms pause in the sender spans
more than two periods. Version A can keep the next read waiting. Version B
can absorb a short stall, but uses RAM and can build up latency. A full queue
drops the newest frame and increments a counter.

We will measure normal operation and a pause after every 100 transmitted
data frames. Three repeats per condition give 12 planned hardware runs.
Board timestamps measure acquisition timing. USB buffering and host scheduling
can change when the same frames reach Python. A smoother trace alone cannot
establish a win if samples are missing.

See the [experiment plan](docs/experiment-plan.md) for the controls, acceptance
criteria, metrics and evidence required to compare both versions.

## Reproduction milestones

1. Pin the Zephyr revision and toolchain. Cross-compile the upstream Hello
   World sample for `b_u585i_iot02a` without a board.
2. Verify the board, serial output and IMU locally. Check all six axes at
   52 Hz before specifying the wire format.
3. Exercise the decoder with labelled synthetic inputs, then test the serial
   controls on hardware. Preserve a reproducible revision of each firmware
   variant and collect the 52 Hz runs.
4. Publish verified build and test steps, a system diagram, representative
   raw data, a comparison plot and a report with limitations.

The first comparison excludes wireless, ROS 2, a GUI and cloud services.
GitHub Actions will cover builds and offline tests. Physical tests will run
on a connected machine.

The [engineering log](docs/progress.md) is in Chinese. [Contributor guidance](AGENTS.md)
describes the daily workflow.
