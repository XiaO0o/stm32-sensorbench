# SensorBench

[![Zephyr 4.5.0](https://img.shields.io/badge/Zephyr-4.5.0-4a6785)](docs/bring-up.md)
[![Board B-U585I-IOT02A](https://img.shields.io/badge/board-B--U585I--IOT02A-4a6785)](#record-your-own-data)
[![Python 3.12](https://img.shields.io/badge/python-3.12-4a6785)](#quick-start)

Tests whether a microcontroller keeps sampling a motion sensor on time while its serial output is blocked.

Sending data over UART can block the thread that sends. If the same thread also reads the sensor, samples come late.
SensorBench compares two versions of a Zephyr firmware for an STM32U585 board. Version A samples and sends in one
thread. Version B has a sampling thread, a sending thread and a queue between them.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/figures/designs-dark.svg">
    <img src="docs/figures/designs-light.svg" width="846" alt="Block diagrams of the two versions, and the times at which each version took a sample around one pause. Version A has a gap of 44.8 ms. Version B keeps intervals of 17.3 and 18.5 ms.">
  </picture>
  <br>
  <em>When the sender pauses for 40 ms, version A stops sampling and version B does not.</em>
</p>

[Quick start](#quick-start) | [Results](#results) | [How it works](#how-it-works) |
[Record your own data](#record-your-own-data) | [Project structure](#project-structure) | [Limitations](#limitations)

## Features

- Two firmware versions with the same sampling code, so only the way of sending differs.
- Time stamps from the microcontroller, so USB and the PC do not affect the timing.
- A binary [frame of 48 bytes](docs/uart-protocol.md) with number, time and CRC, and commands to start and stop a trial.
- A Python recorder that saves the raw bytes before it decodes them, and can replay every recording.
- All recordings are in the repository, so you can repeat the analysis without a board.
- 86 tests in Python, and 15 tests of the firmware modules that run in QEMU.

## Quick start

You need Python 3.12, but no board.

```sh
git clone https://github.com/XiaO0o/stm32-sensorbench.git
cd stm32-sensorbench
pip install -r host/requirements.txt

# Compare the two versions from 12 recorded trials
python -m host.compare results/day10/runs --out captures/comparison

# Check the recordings at 26, 52 and 104 Hz
python -m host.stability results/day11/runs --out captures/stability

# Run the tests
python -m pytest -q
```

The first two programs check the raw bytes against the saved tables, compute the results again and write tables and
pictures to `captures/`.

## Results

In these trials the sender paused for 40 ms after every 100 frames, or not at all. The numbers are medians of three
trials of 60 s.

| Version | Sender | Samples per second | Long gaps per minute | Largest timing error |
| :-- | :-- | --: | --: | --: |
| A, one thread | no pauses | 55.250 | 0 | 1.331 ms |
| B, queue | no pauses | 55.250 | 0 | 1.931 ms |
| A, one thread | 40 ms pauses | 54.717 | 32 | 25.572 ms |
| **B, queue** | 40 ms pauses | **55.250** | **0** | **1.941 ms** |

The timing error is the difference between an interval and the set period T of 19.2 ms. A long gap is an interval of
more than 2T.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/figures/intervals-dark.svg">
    <img src="docs/figures/intervals-light.svg" width="846" alt="Left: every interval of one trial of each version over 60 s. Version A has a row of points above twice the period and one below ten ms. Version B stays in one band. Right: the share of intervals with an error above a given value, for both versions with and without pauses.">
  </picture>
  <br>
  <em>Every interval of one trial per version, and the share of intervals with an error above a given value.</em>
</p>

- In A every pause causes a gap of 44.8 ms and then a short interval of 9.5 ms.
- In B the queue never held more than two of its four frames.
- B needs 1,400 bytes more RAM and 300 bytes more flash.
- A percentile can hide the problem. The pauses touch only 2% of the intervals of A, so its 95th percentile is 1.3 ms
  with and without them.

### Other rates and a 30-minute run

Version B also ran at three rates without pauses. No frame was lost or damaged.

| Setting | Duration | Samples | Measured rate | Largest timing error |
| --: | --: | --: | --: | --: |
| 26 Hz | 10 min | 16,577 | 27.628 Hz | 3.162 ms |
| 52 Hz | 30 min | 99,465 | 55.258 Hz | 1.931 ms |
| 104 Hz | 10 min | 66,313 | 110.522 Hz | 0.715 ms |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/figures/rates-dark.svg">
    <img src="docs/figures/rates-light.svg" width="846" alt="Left: the interval lengths at 26, 52 and 104 Hz as a share of the set period, each with two values and a mean of 0.941. Right: the deviation of the fetch times from a constant rate over 30 minutes, between minus 1.1 and plus 0.8 ms.">
  </picture>
  <br>
  <em>The interval lengths at each rate, and how far the samples drift from a constant rate in 30 minutes.</em>
</p>

The measured rate is 6.3% above the setting at all three. Over 30 min the samples stay within 1.1 ms of a constant
rate.

## How it works

1. The microcontroller reads an ISM330DHCX sensor over I²C at a nominal 52 Hz. It measures acceleration and angular
   velocity on three axes.
2. It stamps each sample right after the fetch, numbers it and packs it into a frame.
3. In A the same thread sends the frame over UART at 115200 baud. In B the frame goes into a queue of four, and a
   second thread sends it. The sampling thread has the higher priority and never waits for the queue. If the queue is
   full, the newest frame is dropped and counted.
4. A [Python program](host/README.md) on the PC saves the raw bytes and decodes them.

## Record your own data

You need a [B-U585I-IOT02A](https://docs.zephyrproject.org/latest/boards/st/b_u585i_iot02a/doc/index.html) board.

1. [Set up Zephyr 4.5.0](docs/bring-up.md).
2. [Build version A or B](firmware/imu_stream/README.md#timed-comparison) and flash it.
3. Record a trial. The [recorder guide](host/README.md#timed-trial) explains the options.

```sh
python -m host.trial --variant B --load delayed --order 1 \
  --image path/to/zephyr.bin --port /dev/cu.usbmodem1303 --out captures/my-trial
```

## Project structure

| Folder | Content |
| :-- | :-- |
| `firmware/` | [Both versions](firmware/imu_stream/README.md), a [text version](firmware/imu_sample/README.md) and a sensor check |
| `host/` | [Receiver, recorder and analysis](host/README.md) in Python |
| `tests/` | Tests of the decoder, the recorder and the firmware modules |
| `results/` | Raw recordings and reports: [motion](results/day4/README.md), [receiver](results/day6/README.md), [version A](results/day7/README.md), [version B](results/day8/README.md), [full queue](results/day8/stress/README.md), [commands](results/day9/README.md), [12 trials](results/day10/README.md), [rates](results/day11/README.md) |
| `docs/` | [Frame format](docs/uart-protocol.md), [experiment plan](docs/experiment-plan.md), [board set-up](docs/bring-up.md), [log](docs/progress.md) in Chinese, and `figures/draw.py`, which draws the figures of this page |

## Limitations

- All trials used one board at rest.
- The pauses were added in software. A pause that is too long for the queue makes B drop frames. A
  [separate test](results/day8/stress/README.md) covers this case.
- All trials of A came before those of B. A slow change over time cannot be told apart from the version.
- Samples are numbered after the fetch, so an update that the sensor overwrote between two fetches stays invisible.
- Neither clock was calibrated. The rates are relative to the clock of the microcontroller.
- The delay from the sensor to the PC was not measured. The queue can add to it.
