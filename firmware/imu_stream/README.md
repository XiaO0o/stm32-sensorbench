# Firmware A · synchronous UART acquisition

[Issue #9](https://github.com/XiaO0o/stm32-sensorbench/issues/9) covers the
first binary sender for the B-U585I-IOT02A. The [text application](../imu_sample/README.md)
remains available as a separate build.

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
the STM32 transmission-complete flag before polling the IMU again. The
5 ms timeout covers only this final check. The byte writes themselves are
blocking. Local completion cannot confirm reception at the host.

## Build and check

Use the [Zephyr v4.5.0 workspace](../../docs/bring-up.md) with the pinned
STM32 and [ST sensor modules](../imu_sample/README.md#build). Start in `work/zephyrproject/zephyr` with
the Zephyr virtual environment active. These commands use the layout
where the repository is under `outputs/stm32-sensorbench`.

```sh
west build -b qemu_cortex_m3 -d ../../day7-frame-test ../../../outputs/stm32-sensorbench/tests/imu_frame
west build -d ../../day7-frame-test -t run
```

The [Ztest suite](../../tests/imu_frame/src/main.c) builds the same C encoder
with Zephyr's software CRC. It compares all 48 bytes with the checked-in
[golden frame](../../tests/fixtures/uart_v1/valid.bin) and checks integer
limits and overflow. Expect three passes and `PROJECT EXECUTION SUCCESSFUL`.
Exit QEMU with Ctrl+A followed by X. The emulated board does not exercise
the STM32 peripherals.

```sh
west build -b b_u585i_iot02a -d ../../day7-imu-a-v2 ../../../outputs/stm32-sensorbench/firmware/imu_stream
shasum -a 256 ../../day7-imu-a-v2/zephyr/zephyr.bin
```

Inspect `zephyr.dts`, `.config`, the ELF entry and the BIN before flashing.
The test image and STM32 image target different processors. Only the
`day7-imu-a-v2` build above is for the physical board. The directory
suffix distinguishes the startup fix from the first local image. Both
use UART v1.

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
See the [hardware report and replay commands](../../results/day7/README.md).
