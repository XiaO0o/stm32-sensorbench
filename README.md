# SensorBench

**How much does a UART stall disturb six-axis sampling on an STM32?**
SensorBench will compare two ways to send the same IMU data at 52 Hz and
measure the timing and data loss trade-offs on a real board.

**Status — in development, Day 1.** The experiment is specified. Hardware is
pending. There is no runnable firmware, host application or measured result yet.

## Planned data path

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

The host will send `START`, `STOP` and `STATUS` over the same link. Debug text
must stay off the binary stream. Firmware will use Zephyr's sensor driver.
Project work covers acquisition, the two transmit paths, framing, error
counters, Python decoding and automated tests. The host tools will use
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
2. Specify the wire format and exercise the decoder with labelled synthetic
   inputs before connecting hardware.
3. Verify the board, IMU and serial controls locally. Preserve a reproducible
   revision of each firmware variant and collect the 52 Hz runs.
4. Publish verified build and test steps, a system diagram, representative
   raw data, a comparison plot and a report with limitations.

The first comparison excludes wireless, ROS 2, a GUI and cloud services.
GitHub Actions will cover builds and offline tests. Physical tests will run
on a connected machine.

The [engineering log](docs/progress.md) is in Chinese. [Contributor guidance](AGENTS.md)
describes the daily workflow.
