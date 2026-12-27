# SensorBench

SensorBench measures whether a microcontroller keeps sampling a motion sensor on time while its serial output is blocked. It compares two versions of a Zephyr firmware for an STM32U585 board. Version A samples and sends in one thread. Version B has a sampling thread, a sending thread and a queue of four frames between them.

With a 40 ms pause of the sender after every 100 frames, version A had 32 sampling intervals per minute longer than twice the set period. Version B had none and needed 1,400 bytes more RAM.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/designs-dark.svg">
  <img src="docs/figures/designs-light.svg" width="846" alt="Block diagrams of the two versions, and the times at which each version took a sample around one pause. Version A has a gap of 44.8 ms. Version B keeps intervals of 17.3 and 18.5 ms.">
</picture>

**Figure 1. The two versions and one pause of the sender.** (a) Grey areas are threads. In A the thread that takes the samples also sends them. (b) Measured fetch times around the fourth pause of trials 02 (A) and 07 (B), on the clock of the microcontroller. The numbers are the intervals in ms.

## Method

**Firmware.** Both versions read an ISM330DHCX sensor (acceleration and angular velocity on three axes) over I²C at a nominal 52 Hz. The microcontroller stamps each sample right after the fetch, numbers it and packs it into a 48-byte [frame with a CRC](docs/uart-protocol.md). A [Python program](host/README.md) on the PC receives the frames over UART at 115200 baud, saves the raw bytes and decodes them. In B the sampling thread has the higher priority and never waits for the queue. If the queue is full, the newest frame is dropped and counted.

**Trials.** Each version ran three times without pauses and three times with them. A trial has 5 s of warm-up and 60 s of measurement. The board lay still.

**Metrics.** Let $\Delta t$ be the time between two fetches on the clock of the microcontroller and $T = 1000/52$ ms the set period. The error of an interval is $e = \lvert \Delta t - T \rvert$. An interval is long if $\Delta t > 2T$. These times do not depend on the USB link or the PC.

## Results

**Pauses of the sender.** In A every pause causes one long interval of 44.8 ms and then a short one of 9.5 ms (Figure 2a). Together they are only 2% of all intervals, so the 95th percentile of the error does not show them (Table 1). B takes two samples during every pause. Its queue never held more than two frames. The 95th percentile of B is 0.6 ms higher than that of A, with and without pauses. A takes 28,012 bytes of flash and 8,080 bytes of RAM, B takes 28,312 and 9,480.

**Table 1.** Medians of three trials of 60 s. The trials contain 96 pauses for A and 99 for B.

| Version | Sender | Rate (Hz) | 95th percentile of $e$ (ms) | Largest $e$ (ms) | Long intervals |
| :-- | :-- | --: | --: | --: | --: |
| A, one thread | no pauses | 55.250 | **1.331** | **1.331** | **0** |
| B, queue | no pauses | 55.250 | 1.931 | 1.931 | **0** |
| A, one thread | 40 ms pauses | 54.717 | **1.331** | 25.572 | 32 |
| B, queue | 40 ms pauses | **55.250** | 1.931 | **1.941** | **0** |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/intervals-dark.svg">
  <img src="docs/figures/intervals-light.svg" width="846" alt="Left: every interval of one trial of each version over 60 s. Version A has a row of points above twice the period and one below ten ms. Version B stays in one band. Right: the share of intervals with an error above a given value, for both versions with and without pauses.">
</picture>

**Figure 2. Sampling intervals with pauses of the sender.** (a) All intervals of trials 02 (A) and 07 (B). (b) Share of intervals with an error above $e$, from all 12 trials. The two curves of B lie on top of each other. The curves of A separate below 2%.

**Rates and long run.** Version B also ran at three rates without pauses. No frame was lost or damaged (Table 2). The measured rate is 6.3% above the setting at all three. At 52 Hz this offset alone gives an error of 1.13 ms. Over 30 min the fetch times stay within 1.1 ms of a constant rate (Figure 3b).

**Table 2.** Version B without pauses.

| Setting (Hz) | Duration (min) | Samples | Measured rate (Hz) | Largest $e$ (ms) | Lost or damaged frames |
| --: | --: | --: | --: | --: | --: |
| 26 | 10 | 16,577 | 27.628 | 3.162 | 0 |
| 52 | 30 | 99,465 | 55.258 | 1.931 | 0 |
| 104 | 10 | 66,313 | 110.522 | 0.715 | 0 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/rates-dark.svg">
  <img src="docs/figures/rates-light.svg" width="846" alt="Left: the interval lengths at 26, 52 and 104 Hz as a share of the set period, each with two values and a mean of 0.941. Right: the deviation of the fetch times from a constant rate over 30 minutes, between minus 1.1 and plus 0.8 ms.">
</picture>

**Figure 3. Three rates and the long run.** (a) Share of each interval length, relative to the set period $T$. Every run has two lengths that are 1.2 ms apart. They include the polling of the sensor and the bus. (b) Fetch times of the 52 Hz run minus a straight line fitted to them. The band spans the smallest and the largest value in each 5 s.

## Usage

The recordings are in the repository, so the analysis runs without a board. It needs Python 3.12:

```sh
pip install -r host/requirements.txt
python -m host.compare results/day10/runs --out captures/comparison
python -m host.stability results/day11/runs --out captures/stability
python -m pytest -q
python docs/figures/draw.py
```

The second and third command check the raw bytes against the saved tables and compute the tables again. The last one draws the figures of this page.

New recordings need a B-U585I-IOT02A board. The steps are in the [report of the 12 trials](results/day10/README.md#reproduction-on-hardware) and in the [guide to the recorder](host/README.md#timed-trial).

| Folder | Content |
| :-- | :-- |
| `firmware/` | [Both versions](firmware/imu_stream/README.md), a [text version](firmware/imu_sample/README.md) and a sensor check |
| `host/` | Receiver, recorder and analysis in Python |
| `tests/` | Tests of the decoder, the recorder and the firmware modules |
| `results/` | Raw recordings and reports: [motion](results/day4/README.md), [receiver](results/day6/README.md), [version A](results/day7/README.md), [version B](results/day8/README.md), [full queue](results/day8/stress/README.md), [commands](results/day9/README.md), [12 trials](results/day10/README.md), [rates](results/day11/README.md) |
| `docs/` | [Frame format](docs/uart-protocol.md), [experiment plan](docs/experiment-plan.md), [board set-up](docs/bring-up.md), [log](docs/progress.md) (in Chinese) |

## Limitations

- All trials used one board at rest.
- The pauses were added in software. A pause that is too long for the queue makes B drop frames. A [separate test](results/day8/stress/README.md) covers this case.
- All trials of A came before those of B. A slow change over time cannot be told apart from the version.
- Samples are numbered after the fetch, so an update that the sensor overwrote between two fetches stays invisible.
- Neither clock was calibrated. The rates are relative to the clock of the microcontroller.
- The delay from the sensor to the PC was not measured. The queue can add to it.
