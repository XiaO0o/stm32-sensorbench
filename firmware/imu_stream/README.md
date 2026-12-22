# IMU streaming · synchronous A and queued B

[Issue #9](https://github.com/XiaO0o/stm32-sensorbench/issues/9) covers the
first binary sender for the B-U585I-IOT02A. The [text application](../imu_sample/README.md)
remains available as a separate build. [Issue #11](https://github.com/XiaO0o/stm32-sensorbench/issues/11)
adds a dedicated UART thread. Both builds use the same acquisition code.

## Data path

[One thread](src/main.c) checks the ISM330DHCX configuration on I2C2
(address 0x6B), then polls both data-ready flags. The profile matches the
text build at nominal 52 Hz, ±4 g and ±500 degrees/s. The accelerometer
and gyroscope are read sequentially. The MCU stamps the completed fetch
before conversion. This time includes the polling and bus latency.

Each boot reads a 32-bit identifier from the STM32 entropy device.
The count of completed six-axis reads supplies the next sequence number
before encoding. Read errors do not consume a number. Conversion errors
and transmit timeouts do. Unsigned sequence numbers wrap modulo 2^32.

[The encoder](src/frame.c) converts each axis to millionths in a signed
64-bit intermediate and rejects values outside int32. It writes the
[UART v1 fields](../../docs/uart-protocol.md) explicitly in little-endian
order. Only bytes 2 through 45 enter the CRC. Struct padding never enters
the output. The IMU axes stay in native XYZ order.

USART1 uses 115200 8N1. The console, boot banner, printk and logs are off.
The [Zephyr STM32 driver](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/drivers/serial/uart_stm32.c#L807-L852)
waits until it can write each byte. After the last write, the sender checks
the STM32 transmission-complete flag. In A, acquisition waits for this check.
In B, the UART thread does the waiting. The
5 ms timeout covers only this final check. The byte writes themselves are
blocking. Local completion cannot confirm reception at the host.

## Queued transmission

The main thread (preemptive priority 0) polls, fetches, timestamps, numbers
and encodes each sample. It calls [frame_queue_put](src/frame_queue.c)
with a complete 48-byte frame. Zephyr copies the bytes, so the producer
can reuse its buffer immediately. A full FIFO returns `-ENOMSG` with
`K_NO_WAIT`. The incoming frame is discarded and its sequence number
remains consumed. The four older frames retain their order.

The sender (preemptive priority 1, 1,024-byte stack) waits on the queue
with `K_FOREVER`. It owns USART1 and the send and timeout counters.
Only the producer writes the read and queue counters. The single-core
priority order lets it sample queue depth after each put before the sender
can run. A waiting sender may receive a frame directly, so even a busy
stream can have a peak buffered depth of zero. The queue stores at most
192 bytes of payload, excluding the frame already held by the sender.

`stats.queue` tracks accepted frames, dropped frames and peak buffered
depth. For a settled snapshot before counter wrap, expect
`reads = conversion_errors + accepted + dropped`. An accepted frame
may still be buffered or in flight. Only compare accepted with
`sent + tx_timeouts` after draining. The debugger fields are volatile
for visibility. They do not synchronize threads or form an atomic snapshot.

## Binary control

Use the same workspace and working directory as [below](#build-and-check).
Add `control.conf` for the [request/reply protocol](../../docs/uart-protocol.md#binary-commands).
The builds without it still stream on boot. The batch stress mode cannot
drain an arbitrary number of frames on demand, so it excludes control.

```sh
west build -b b_u585i_iot02a -d ../../day9-imu-a ../../../outputs/stm32-sensorbench/firmware/imu_stream -- -DEXTRA_CONF_FILE=control.conf
west build -b b_u585i_iot02a -d ../../day9-imu-b ../../../outputs/stm32-sensorbench/firmware/imu_stream -- '-DEXTRA_CONF_FILE=queued.conf;control.conf'
```

The USART1 interrupt handler drains bytes into a 64-byte FIFO without
waiting. Excess bytes are discarded. Keep one command outstanding.
The main thread waits for input while idle and polls the FIFO between
reads while running. IDLE suspends application reads. The IMU stays
configured and its first available reading may predate START.

Only the main thread handles commands. It pauses acquisition for each
reply. A has finished its last synchronous send by this point. In B the
sender atomically publishes one completion per successful send or timeout.
The main thread sleeps in 1 ms steps until completions equal accepted
frames, including any direct handoff. No producer can enqueue during
this wait. The main thread now owns TX for the entire reply, then resumes
the selected state. Control requests can perturb sampling. Keep them out
of timed performance windows. See the [host check](../../host/README.md#control-check).

## Timed comparison

Build once per architecture. The [benchmark commands](../../docs/uart-protocol.md#benchmark-extension)
select the load without changing the image. Use the same workspace and
working directory as below. Keep the quotes around each CMake list.

```sh
west build -b b_u585i_iot02a -d ../../day10/a ../../../outputs/stm32-sensorbench/firmware/imu_stream -- '-DEXTRA_CONF_FILE=control.conf;benchmark.conf'
west build -b b_u585i_iot02a -d ../../day10/b ../../../outputs/stm32-sensorbench/firmware/imu_stream -- '-DEXTRA_CONF_FILE=queued.conf;control.conf;benchmark.conf'
```

Check the generated configuration for benchmark and control support,
queueing only in B and no batch stress mode. The [window logic](src/benchmark.c)
uses the acquisition timestamp even if a frame completes transmission
after the window ends. A runs the extra sleep in its synchronous send path.
B runs it in the dedicated sender. Only that sender writes its event log.
The producer waits for the final completion before reading the log.
Both images reserve 40 events. Any excess still triggers the sleep and
increments the count, which makes the host reject the incomplete log.
Use the [trial recorder](../../host/README.md#timed-trial) after verifying
each image on the intended board.

## Queued stability build

Use the same workspace as below. Build one B image for all three
[long-run commands](../../docs/uart-protocol.md#queued-stability-runs).

```sh
west build -b b_u585i_iot02a -d ../../day11/stability ../../../outputs/stm32-sensorbench/firmware/imu_stream -- '-DEXTRA_CONF_FILE=queued.conf;control.conf;benchmark.conf;stability.conf'
```

Verify that queueing, control, benchmark and stability support are enabled
and queue stress is disabled. The devicetree still selects 52 Hz at boot.
For each idle start, the main thread calls Zephyr's `sensor_attr_set`
with `SENSOR_ATTR_SAMPLING_FREQUENCY` for acceleration and angular velocity.
It reads CTRL1_XL and CTRL2_G over I2C2 and checks the requested rate
and ranges before replying. A failed update leaves the board idle. Both
channels are configured again on the next start. Rate changes occur before
warm-up and never inside a measurement window. See the
[recorder instructions](../../host/README.md#rate-and-stability-trials).

## Build and check

Use the [Zephyr v4.5.0 workspace](../../docs/bring-up.md) with the pinned
STM32 and [ST sensor modules](../imu_sample/README.md#build). Start in `work/zephyrproject/zephyr` with
the Zephyr virtual environment active. These commands use the layout
where the repository is under `outputs/stm32-sensorbench`.

```sh
west build -b qemu_cortex_m3 -d ../../day8-frame-test ../../../outputs/stm32-sensorbench/tests/imu_frame
west build -d ../../day8-frame-test -t run
```

The [Ztest suite](../../tests/imu_frame/src/main.c) builds the same C encoder
with Zephyr's software CRC. It compares all 48 bytes with the checked-in
[golden frame](../../tests/fixtures/uart_v1/valid.bin) and checks integer
limits and overflow. The [queue tests](../../tests/imu_frame/src/queue.c)
check frame copying, FIFO slot reuse, a waiting receiver, exact drops
and ordering after draining. Three [control tests](../../tests/imu_frame/src/control_test.c)
check request recovery, replies and state changes. Six [benchmark tests](../../tests/imu_frame/src/benchmark_test.c)
cover time boundaries, sender cadence, telemetry, busy starts, long windows
and rate verification. Expect 15 passes and
`PROJECT EXECUTION SUCCESSFUL`.
Exit QEMU with Ctrl+A followed by X. The emulated board does not exercise
the STM32 peripherals.

```sh
west build -b b_u585i_iot02a -d ../../day8-imu-a ../../../outputs/stm32-sensorbench/firmware/imu_stream
west build -b b_u585i_iot02a -d ../../day8-imu-b ../../../outputs/stm32-sensorbench/firmware/imu_stream -- -DEXTRA_CONF_FILE=queued.conf
west build -b b_u585i_iot02a -d ../../day8-imu-stress ../../../outputs/stm32-sensorbench/firmware/imu_stream -- '-DEXTRA_CONF_FILE=queued.conf;stress.conf'
shasum -a 256 ../../day8-imu-{a,b,stress}/zephyr/zephyr.bin
```

Inspect `zephyr.dts`, `.config`, the ELF entry and the BIN before flashing.
Keep the three board builds in separate directories to isolate cached
configuration. The default build is A. Only B and its stress build enable
`CONFIG_SENSORBENCH_QUEUED`. Verify that `CONFIG_SENSORBENCH_QUEUE_STRESS`
is off for normal B. Never flash the QEMU image to the STM32.

## Overflow check

The stress image gates the sender with a binary semaphore. Every eight
enqueue attempts release one batch of four dequeues. The producer
never waits on the semaphore. If the queue drains before the next offer
and there are no other errors, the expected trace starts with
`0 1 2 3 | 8 9 10 11 | 16 17 18 19`. Each complete batch adds four
accepts and four drops. Check the actual counters and frame order before
attributing any gaps. A capture may start or end mid-batch. Preserve all
bytes, split by boot and exclude intervals across gaps.

Use this image only for overload validation. Its deliberate drops are
separate from the normal capture and the planned comparison trials.

## Startup recovery

If the IMU fails to initialize on this single-controller bus, the application
checks PH4 (SCL) and PH5 (SDA) twice, sleeping 1 ms between checks. Only two
observations of SCL high and SDA low trigger one `i2c_recover_bus()` call.
The overlay specifies open-drain GPIOs so a high output releases the line.
Zephyr's [bus clear routine](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/drivers/i2c/i2c_bitbang.c)
uses nine clocks per [UM10204 §3.1.16](https://www.nxp.com/docs/en/user-guide/UM10204.pdf#page=19).
After a successful clear the application calls `device_init(imu)` once.
The normal startup path skips recovery. Sampling never invokes it.

Check `stats.recovery_attempts` before interpreting `stats.recovery_error`.
An attempt count of zero means the clear was skipped. A successful clear
can still be followed by an initialization failure in `stats.init_error`.
Collect these diagnostics outside the measurement window.

## Diagnostics and validation

The ELF symbol `stats` exposes initialization status, the raw
`INTERNAL_FREQ_FINE` byte, read and conversion counters, completed sends
and final-flag timeouts for debugger inspection. Read its address from
the exact ELF. A live read can span multiple updates. The optional
frequency register read returns a sentinel of -1 on failure.

For a valid byte, interpret it as signed two's complement. At the 52 Hz
setting the [ISM330DHCX datasheet, section 9.52](https://www.st.com/resource/en/datasheet/ism330dhcx.pdf#page=79)
estimates the output rate as `6667 * (1 + 0.0015 * signed_value) / 128` Hz.
Keep the nominal 52 Hz timing reference and report the estimate separately
from observed MCU intervals. This check alone cannot identify the cause
of a discrepancy.

Use the [Python receiver](../../host/README.md) with the enumerated serial
port. Preserve raw bytes and capture at least ten seconds of increasing
MCU time within one boot. Check error offsets, sequence continuity and
valid timing pairs. Replay the saved bytes and compare both CSV files.
This functional check is separate from the [A/B trials](../../docs/experiment-plan.md).
See the [Day 7 baseline](../../results/day7/README.md) and
[Day 8 queue measurements and replay commands](../../results/day8/README.md).
