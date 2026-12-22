# IMU acquisition under periodic UART stalls

[Issue #15](https://github.com/XiaO0o/stm32-sensorbench/issues/15) compares
synchronous transmission (A) with a separate sender and a four-frame
drop-newest queue (B). The [plan](../../docs/experiment-plan.md#core-hardware-runs)
fixes the order and metrics before collection.

**The queued build kept sampling through all 99 injected waits.**
With the same delay policy, the synchronous build produced 32 long
intervals per minute and the queued build produced zero. The queued
build used 1,400 more bytes of linked RAM and its 95th-percentile
absolute interval error was 0.600 ms higher under both loads.

![Per-run timing, pauses and acquisition rates for the four conditions](comparison.png)

Each row shows three runs, vertically offset in time order to reveal
ties. The number at right is the median of those runs. The rate axis
is expanded to show small differences. The pause threshold is twice
the nominal period, about 38.462 ms.
[Vector figure](comparison.svg) · [Per-run data](runs.csv) · [Medians](medians.csv)

## Measurement

A stationary B-U585I-IOT02A uses the ISM330DHCX at nominal 52 Hz,
±4 g and ±500 degrees/s. USART1 runs at 115200 8N1 via ST-LINK on CN8.
The MCU timestamps a successful fresh fetch before encoding. Each trial
has a 5 s warm-up and a 60 s half-open measurement window. The host
listens for about 66 s and sends STOP. The board drains pending work
before reporting its window counters, event log and final status.

In delayed trials, the sender requests 40 ms of sleep after each 100th
successful data transmission belonging to the window. The injection
counter starts at zero. Warm-up, guard frames, commands and failed sends
do not advance it. The event timestamps bracket the wait. See the
[protocol](../../docs/uart-protocol.md#benchmark-extension) for the wire format.

## Reproduction on hardware

Use the [pinned environment](../../docs/bring-up.md#build-inputs) with
Zephyr v4.5.0 (`41d10b59730406bbab4ca9f1fbbe9e96aafb4966`), SDK 1.0.1
and the [two benchmark builds](../../firmware/imu_stream/README.md#timed-comparison).
Both images use the same source tree, with `queued.conf` added only for B.
The source baseline was [a9feb52](https://github.com/XiaO0o/stm32-sensorbench/commit/a9feb52184688e29a677756de03f7e03da373957).
The benchmark changes were local at capture time. To reproduce the images,
use [the verified Day 10 revision](https://github.com/XiaO0o/stm32-sensorbench/tree/4118931ec0d29ccc1472de27afd7f0e25a9a2dff).
Later firmware changes can produce different binaries. Each recording identifies the exact
firmware inputs, generated configuration and BIN by SHA-256.

| Build | Flash (B) | Linked RAM (B) | BIN SHA-256 |
| --- | ---: | ---: | --- |
| A | 28,012 | 8,080 | `d7e5bf6806b9c1f676eb603f25dde8809b2fd0f4c7bedb362785d2d0344dc350` |
| B | 28,312 | 9,480 | `92874958fb3b33dd9f60af041e55b92a36d0462b8562c17354fe79c558e6fca6` |

The priority-0 producer checks both ready flags. In B a priority-1 sender
uses a 1,024-byte stack and a four-slot FIFO with 48 bytes per slot.
The benchmark state occupies 1,016 bytes in each build. Linked RAM
includes allocated stacks. Runtime stack peaks were not measured.

Test one image at a time. On the test Mac the owner ran STM32CubeProgrammer
2.24.0 via ST-LINK V3J8M3 at 1000 kHz under reset. Verify the target and
image before writing. Each flash replaces the installed application.
Use the [CLI location](../../docs/bring-up.md#macos-swd-identification-on-2026-12-18)
for `cli` in the outer workspace. This example programs A. After finishing
its six trials, repeat with `work/day10/b/zephyr/zephyr.bin`.

```sh
"$cli" -c port=SWD mode=UR freq=1000 -w work/day10/a/zephyr/zephyr.bin 0x08000000 incremental -v -rst
```

Confirm verify and reset success. From the Git root, activate the
[host environment](../../host/README.md#reproduce-the-offline-run) and
run `python -m serial.tools.list_ports -v` to identify the port after
each reset. Adapt the [single-trial command](../../host/README.md#timed-trial)
for each row. Use the actual image path, unique output directory, order
and load. Keep the board still. The schedule is A normal, delayed,
delayed, normal, normal, delayed followed by B delayed, normal, normal,
delayed, delayed, normal. Verify each replay before continuing. Keep
failed attempts separately and use a new directory for a retry.

## Evidence

### Results by condition

All 12 trials on December 21, 2026 completed on the first attempt.
Boot IDs were 3776945444 for A and 1856848629 for B. No resets occurred
within either block. Each row gives the median of three 60 s windows.
Fresh reads, successful transmissions and unique deliveries agreed in
every window, so the same rate applies to acquisition and delivery.

| Condition | Run IDs | Samples | Rate (Hz) | P95 error (ms) | Max error (ms) | Intervals above 2T |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A normal | 01, 04, 05 | 3,315 | 55.250 | 1.331 | 1.331 | 0 |
| A delayed | 02, 03, 06 | 3,283 | 54.717 | 1.331 | 25.572 | 32 |
| B normal | 08, 09, 12 | 3,315 | 55.250 | 1.931 | 1.931 | 0 |
| B delayed | 07, 10, 11 | 3,315 | 55.250 | 1.931 | 1.941 | 0 |

Both errors are absolute differences from T = 1000/52 ms. The observed
normal rates agree with the [earlier hardware check](../day4/README.md).
Keeping the nominal reference means the errors reflect both rate offset
and timing variability.

### Synchronous A

All 96 measured waits across the delayed runs lasted 40.080 ms on the
MCU clock. Each triggering frame was followed by a 44.803 ms acquisition
interval. The subsequent interval was 9.497 ms. These rare events left
P95 unchanged. Each delayed run delivered 32 fewer samples than each
normal run. No sequence numbers were missing, and the board reported
no read errors, conversion errors or timeouts. Sensor updates between
fetches are unobserved, so the read-count difference alone cannot count
overwritten updates.

### Queued B

The median rate held at 55.250 Hz with the delay enabled. The maximum
absolute error increased by 0.010 ms. The peak queue occupancy in each
measurement window rose from zero to two of four slots. The status
reply also reports a boot-wide peak, which can persist across runs.
The table uses the window peak.

### Individual windows

Across 39,686 samples, all 39,674 adjacent within-run intervals were
eligible. Each run starts with one sample without a predecessor.
Every run had zero excluded pairs, missing sequences, duplicates, queue
drops, read or conversion failures and send timeouts. The receiver found
zero CRC failures or unparsed bytes in the data streams. The
[full table](runs.csv) keeps these counts separate.

| Run | Samples | Eligible | Rate (Hz) | P95 (ms) | Max (ms) | Above 2T | Waits | Peak queue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [01 A normal](runs/01-a-normal) | 3315 | 3314 | 55.250 | 1.331 | 1.331 | 0 | 0 | — |
| [02 A delayed](runs/02-a-delayed) | 3283 | 3282 | 54.717 | 1.331 | 25.572 | 32 | 32 | — |
| [03 A delayed](runs/03-a-delayed) | 3283 | 3282 | 54.717 | 1.331 | 25.572 | 32 | 32 | — |
| [04 A normal](runs/04-a-normal) | 3315 | 3314 | 55.250 | 1.331 | 1.331 | 0 | 0 | — |
| [05 A normal](runs/05-a-normal) | 3315 | 3314 | 55.250 | 1.331 | 1.331 | 0 | 0 | — |
| [06 A delayed](runs/06-a-delayed) | 3283 | 3282 | 54.717 | 1.331 | 25.572 | 32 | 32 | — |
| [07 B delayed](runs/07-b-delayed) | 3315 | 3314 | 55.250 | 1.931 | 1.941 | 0 | 33 | 2 |
| [08 B normal](runs/08-b-normal) | 3315 | 3314 | 55.250 | 1.931 | 1.931 | 0 | 0 | 0 |
| [09 B normal](runs/09-b-normal) | 3316 | 3315 | 55.267 | 1.931 | 1.931 | 0 | 0 | 0 |
| [10 B delayed](runs/10-b-delayed) | 3316 | 3315 | 55.267 | 1.931 | 1.941 | 0 | 33 | 2 |
| [11 B delayed](runs/11-b-delayed) | 3315 | 3314 | 55.250 | 1.931 | 1.941 | 0 | 33 | 2 |
| [12 B normal](runs/12-b-normal) | 3315 | 3314 | 55.250 | 1.931 | 1.931 | 0 | 0 | 0 |

### What happened while the sender slept?

![MCU acquisition intervals aligned to the triggering frame](events.png)

The horizontal axis counts samples. Offset 0 is the frame that triggered
the wait. The interval at +1 runs from that sample to the next one.
Shading highlights that step. Dashed lines mark the nominal period T
and the pause threshold 2T. Dots show individual intervals with a small
horizontal offset to reveal ties. Lines connect pointwise medians across
events. These events share runs and are not independent trials.
[Vector figure](events.svg) · [All wait timestamps](waits.csv)

In A, **none of 96 waits** contained a new acquisition timestamp. In B,
**all 99 waits** lasted 40.069 ms and each contained two fresh samples.
The counts use the half-open interval from the MCU timestamp just before
sleep to the timestamp just after waking. All waits fit inside the
measurement windows. The trigger is based on successful transmissions.
With more frames sent, B reached the 3,300th frame and triggered one
additional wait per delayed run.

For example, in run 07 the sender waited after sequence 377 from
29,098,840 to 29,138,909 µs. Sequences 378 and 379 carry timestamps
29,111,925 and 29,130,416 µs. Their timestamps fall inside the wait even
though they arrived later over UART. The queue let the producer continue
while the sender slept.

### Design implications and limits

For this workload, choose B when long acquisition gaps would invalidate
a measurement. A used 300 fewer bytes of flash and 1,400 fewer bytes of
linked RAM. It also had lower P95 error, even under delay. Only 32 of
3,282 intervals in each delayed A run exceeded 2T, so P95 alone misses
the stalls. The experiment does not isolate the cause of the P95 difference.

The sender slept in software. The test did not induce a physical UART
fault or measure end-to-end latency. A queued sample may reach the host
later. Longer stalls can fill the queue, as shown in the separate
[overload test](../day8/stress/README.md). One stationary board, one
configured rate, three repeats and a fixed A-then-B order limit the
conclusion. Time drift between blocks and longer-term behavior remain
unmeasured.

### Recording layout

Each directory under [runs](runs) contains the following files.

| File | Contents |
| --- | --- |
| `run.json` | Start time, order, condition, configuration and hashes of the image, firmware inputs and raw traces |
| `tx.bin`, `rx.bin` | Host requests and all received bytes, including warm-up and control traffic |
| `summary.json` | Boot ID, measurement bounds, snapshots, counters, injection times, exclusions and metrics |
| `samples.csv.gz` | Losslessly compressed CSV of the measured samples with MCU timestamps and original RX offsets |

### Offline reproduction

From the repository root in the
[host environment](../../host/README.md#reproduce-the-offline-run),
verify the [checksums](SHA256SUMS) and regenerate all tables and figures.
Choose a new output directory on each replay. No board is required.

```sh
(cd results/day10 && shasum -a 256 -c SHA256SUMS)
python -m host.compare results/day10/runs --out captures/comparison
cmp results/day10/runs.csv captures/comparison/runs.csv
cmp results/day10/medians.csv captures/comparison/medians.csv
cmp results/day10/waits.csv captures/comparison/waits.csv
```

The comparison tool decodes the raw bytes and checks each regenerated
summary and CSV against the archive before combining runs. To inspect
one recording separately, run the following commands.

```sh
python -m host.trial --replay results/day10/runs/01-a-normal --out captures/check-01
cmp results/day10/runs/01-a-normal/summary.json captures/check-01/summary.json
gzip -dc results/day10/runs/01-a-normal/samples.csv.gz | cmp - captures/check-01/samples.csv
```

The MCU clock defines acquisition intervals. The nominal period is
1000/52 ms, even when the observed rate differs. Compute absolute error
only for adjacent CRC-valid consecutive samples in the same window.
P95 uses linear interpolation at zero-based rank 0.95 × (n − 1) in
the sorted errors. Count a long interval when Δt exceeds
2000/52 ms. The delivered rate uses unique valid samples. A gap in
sample numbering cannot identify a transport fault on its own, and
continuous numbering cannot reveal sensor updates missed before a fetch.
