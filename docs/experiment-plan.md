# Does a blocked UART change IMU acquisition timing?

**All 12 comparison runs completed on December 21, 2026.**
See the [hardware report and replay instructions](../results/day10/README.md).
The following plan records the controls and acceptance criteria. The primary question
is whether separating acquisition from transmission reduces long pauses at
52 Hz. A queue can add delay, consume RAM and discard frames. Either design
may perform better, or the evidence may be inconclusive.

## What changes between builds

Use the same ST B-U585I-IOT02A, Zephyr revision, IMU driver, output data rate,
scale, freshness check, timestamp source, wire format, baud rate and host
recorder. Keep the acquisition priority and build options fixed where possible.
Record any differences and retain a rebuildable commit for each variant.

For each fresh six-axis read, take a monotonic MCU timestamp immediately
after a successful fetch. Assign the next sequence number before sending or
attempting to enqueue. Use a data-ready signal or check the new-data flags
when polling. Count failed reads separately. A repeated numeric value alone
does not identify a stale sample.

| Variant | Acquisition thread | When transmission stalls |
| --- | --- | --- |
| A · synchronous | Read, stamp, number and send before the next read. | The same thread waits. |
| B · queued | Read, stamp, number and try a nonblocking enqueue. A separate thread sends in order. | On a full queue, discard the incoming frame and increment the drop counter. |

Fix and record B's queue capacity, item size and thread priorities before the
first run. Record maximum depth and memory cost. A queue can hide a transmission
delay from the sampler while increasing the age of the received data.

## Acceptance before comparison

The board-free build, USB enumeration, [Hello World boot and UART
output](bring-up.md#hello-world-on-hardware) and [IMU identity
check](bring-up.md#imu-hardware-result) passed. The [motion check](../results/day4/README.md)
confirmed gravity reversal and a dominant Z response to rotation.
The text build yielded about 55.25 Hz at a 52 Hz setting. Retain the
nominal timing reference and investigate the offset before comparing A and B.
The [UART v1 data frame](uart-protocol.md) and its
[synthetic test vectors](../tests/fixtures/uart_v1/cases.json) have been
checked offline. The [receiver tests](../results/day6/README.md) verified
streaming recovery and CSV output with synthetic data. The
[synchronous hardware check](../results/day7/README.md) verified binary
transmission and replay. The [queued sender check](../results/day8/README.md)
verified normal delivery and drop-newest behavior under a separate overload.
Both [control builds](../results/day9/README.md) passed the start, stop,
status, invalid-input and powered serial reconnection checks.
The frequency estimate from the sensor agrees
closely with the observed rate. Keep the nominal reference for both builds.
Save pass and failure counts, failure reasons and the corresponding inputs
separately for offline and hardware tests.

| Check | Acceptance criterion | Evidence |
| --- | --- | --- |
| Board-free build | A clean Zephyr Hello World build for `b_u585i_iot02a` exits successfully and produces a nonempty `build/zephyr/zephyr.elf`. | Command, versions, revision, target and build output |
| Protocol | Specify sync header, length, sequence, MCU time, six axes and CRC. Define widths, byte order, signedness, scales, units, time resolution, CRC parameters and coverage, restart and wrap rules. | English specification and known-good frames |
| Offline decoder | Feed valid, split, truncated, concatenated and bad-CRC inputs. Emit each intact frame once, reject corrupt frames, count errors and recover at the next valid frame. Verify known CSV values and interval calculations. | Labelled synthetic fixtures, pytest results and separate replay reports |
| USB enumeration | Connect a data-capable Micro-B cable at CN8. Identify ST-LINK and match its USB identifiers to the virtual serial port. | USB and serial inventories before and after connection |
| Boot and UART | Flash Hello World, reset and verify its text on the enumerated port at 115200 8N1. | Board revision, port settings, boot log |
| IMU identity | On I2C2 at 7-bit address `0x6B`, read register `0x0F` (WHO_AM_I) and expect `0x6B`. The address and ID have distinct meanings. | Bus, register and actual response |
| Motion | Hold still for 10 s, flip and hold for 10 s, then rotate about a known axis for 10 s. Check gravity magnitude near 9.81 m/s² and near-zero angular rate at rest, a sign change on the gravity axis and a response on the rotation axis. | Annotated six-axis trace with units. This checks orientation and units only. |
| Control and recovery | Verify `START` begins acquisition, `STOP` halts it and `STATUS` agrees with state and counters. Reject an invalid command without changing state. Close and reopen the port, query state and resume a valid stream. Exclude console text from binary data. | Local automated test log, status snapshots and raw bytes |
| Queue overflow | In a separate stress check, fill B's queue. Verify that acquisition continues, the new frame is dropped, queued frames remain ordered and the counter advances. | Sequence trace, queue depth and drop count |

Check the board against [ST UM2839, sections 6 and 7.9](https://www.st.com/resource/en/user_manual/um2839-discovery-kit-for-iot-node-with-stm32u5-series-stmicroelectronics.pdf)
and [the ISM330DHCX datasheet, section 9.11](https://www.st.com/resource/en/datasheet/ism330dhcx.pdf).
Compare the exact build's `zephyr.dts` with the board wiring before relying
on the bus and data-ready pin.

## Core hardware runs

For the [Day 10 recorder](../host/README.md#timed-trial), fix the order
before the first trial. Run A in N D D N N D order and B in D N N D D N
order (N = normal, D = delayed). The single change of firmware reduces
reflashing. Architecture is confounded with block order, so uncontrolled
time drift remains a limitation. Keep the same cable, board, host and
physical position. Record retries separately. Use linear interpolation
at rank 0.95 × (n − 1) in zero-based sorted absolute errors.

| Condition | Output rate | Extra sender delay | Repeats | Measured per repeat |
| --- | --- | --- | --- | --- |
| A normal | 52 Hz | None | 3 | 60 s |
| A delayed | 52 Hz | 40 ms every 100 data frames | 3 | 60 s |
| B normal | 52 Hz | None | 3 | 60 s |
| B delayed | 52 Hz | 40 ms every 100 data frames | 3 | 60 s |

1. Use UART at 115200 8N1 and keep the board still. Record run order.
   Warm up for **5 s** before each **60 s** measurement. Exclude warm-up
   frames and use counter deltas for the measured window.
2. In delayed runs, start the injection counter at zero for the first
   measured frame. In the sending thread, wait 40 ms after every 100th
   transmitted data frame from the measurement window. Exclude control
   replies. Keep the sample sequence independent of this counter. Record
   injection counts and timestamps. The baud rate stays fixed.
3. Define the window by board acquisition time. Preserve trailing queued
   frames while draining. Save the original byte stream, decoded CSV, run ID,
   condition, revisions, configuration, counter snapshots and any reset
   events. Keep incomplete attempts with reasons and repeat them separately.

## Analysis and completion

For each run use `T = 1000 / 52 ms` (approximately 19.23 ms). Split data at
restarts and unwrap counters only by the protocol rules. Within a single
boot, subtract adjacent board timestamps only for CRC-valid consecutive
sequence numbers. Exclude gaps, duplicates, out-of-order frames and ambiguous
wraps. Report eligible and excluded interval counts. Keep long intervals
when sequence numbers are consecutive. Host arrival times include buffering
and scheduling delays and cannot substitute for acquisition timestamps.

| Per-run quantity | Definition |
| --- | --- |
| Absolute interval error | Compute `abs(Δt − T)` in ms. Report P95 and maximum. Document the percentile method. |
| Long pauses | Count eligible intervals with `Δt > 2T`. Rare stalls may leave P95 nearly unchanged. |
| Effective acquisition rate | Successful fresh reads from MCU counters divided by measured seconds. |
| Delivered rate | Unique valid samples captured from the same window divided by measured seconds. |
| Loss and errors | Report successful reads, read failures, queue drops, CRC failures and missing sequence numbers separately. A gap cannot locate the loss. Never add overlapping counts. |

Report each run and the **median of the three per-run values** for each
condition. Compare A against B under the same load and each design against
its own normal runs. Explain the trade-offs and any missing data. A stalled
reader can miss sensor updates without a sequence gap. Dropped frames can
also hide jitter, so report rates and exclusions alongside interval metrics.

**Completion requires** 12 complete hardware logs with metadata, both firmware
revisions, repeatable analysis steps, a per-run table, a comparison plot and
limitations. Report unavailable metrics as unmeasured. There is no required
winner or assumed performance threshold.

## Rate and stability extension

All three planned windows completed on December 21, 2026.
See the [measurements and replay instructions](../results/day11/README.md).

[Issue #17](https://github.com/XiaO0o/stm32-sensorbench/issues/17) extends
the queued design. Keep the Day 10 comparison and all its inputs separate.
Use one [stability build](../firmware/imu_stream/README.md#queued-stability-build)
with the same ranges, queue and UART settings. Keep the board stationary.
Run in the order below with no injected stalls. Allow 5 s of warm-up
before each continuous measurement. Use a separate directory per attempt.

| Run | Nominal rate | Window | Nominal T |
| --- | ---: | ---: | ---: |
| Low | 26 Hz | 600 s | 38.462 ms |
| High | 104 Hz | 600 s | 9.615 ms |
| Stability | 52 Hz | 1,800 s | 19.231 ms |

The 52 Hz setting provides a reference to the original normal-load runs.
Validate both readbacks, timestamps, boot ID, duration, counter balance
and final drain before accepting a run. Never join partial attempts.
Keep the original bytes and failure reason for each interruption.
Apply the same metrics using T = 1000 / nominal Hz in ms and each
window's duration. Report peak queue depth, observed resets and anomaly
times where available. Separate acquisition events from corrupt byte offsets
and aggregate counters. A completed measurement may contain errors.
One run per profile cannot establish long-term reliability.
