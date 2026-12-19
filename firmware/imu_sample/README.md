# ISM330DHCX six-axis acquisition check

This application runs continuously on the B-U585I-IOT02A. It uses the
Zephyr sensor driver to read both channels over I2C2. It does not modify
the separate [identity diagnostic](../imu_id/src/main.c).

## Build

Start in the Zephyr source root with the virtual environment active.
Use the [bring-up workspace](../../docs/bring-up.md) and a separate build
directory. In the recorded layout the repository is under
`outputs/stm32-sensorbench` and Zephyr is under `work/zephyrproject/zephyr`.

```sh
west update --narrow -o=--depth=1 hal_st
west build -b b_u585i_iot02a -d ../../day4-imu-sample ../../../outputs/stm32-sensorbench/firmware/imu_sample
shasum -a 256 ../../day4-imu-sample/zephyr/zephyr.bin
```

Zephyr v4.5.0 pins `hal_st` to `ce795a9b0de623022c17d2ff394587c024aec850`.
Check the generated devicetree and configuration before programming.
The [overlay](app.overlay) sets both output rates to 52 Hz, the
accelerometer range to ±4 g and the gyroscope range to ±500 degrees/s.
Changing the ranges or rates also requires updating the register check
and the units or rate label in [main.c](src/main.c) as applicable.

## Inspect one boot

Use the ST-LINK virtual port at 115200 8N1. Programming replaces the
previous image. Verify the board, backup and binary first. The command
below assumes the [macOS CLI path](../../docs/bring-up.md#macos-swd-identification-on-2026-12-18)
is set and the working directory is the parent of `work/`.

```sh
"$cli" -c port=SWD mode=UR freq=1000 -w work/day4-imu-sample/zephyr/zephyr.bin 0x08000000 incremental -v -rst
```

Check the reported programming result and the serial output separately.
The firmware checks the rate and range fields of CTRL1_XL and CTRL2_G.
It polls the [STATUS_REG flags, section 9.26](https://www.st.com/resource/en/datasheet/ism330dhcx.pdf#page=63)
until both XLDA and GDA are set. A 1 ms sleep limits polling while waiting.
The driver reads the two sets of axes sequentially. Both sets are ready,
but their exact physical sampling instants may differ.

## Temporary text output

```text
seq,t_us,ax,ay,az,gx,gy,gz,read_errors
```

- `seq` starts at zero for each boot. Successful samples receive a number before printing.
- `t_us` is the monotonic MCU cycle count converted to microseconds just after the driver fetch. It includes polling and bus latency.
- Acceleration is in m/s² and angular velocity in rad/s. Both use the native sensor X, Y, Z order with no rotation or bias correction.
- `read_errors` counts failed status reads, fetches or channel conversions since boot. Waiting for new data does not count as an error.
- Lines starting with `#` are diagnostics. Keep them in the raw capture. Split the run at resets.

Check the [motion criteria](../../docs/experiment-plan.md#acceptance-before-comparison)
in three separate 10-second windows. Compare consecutive MCU timestamps
against 1000/52 ms. Synchronous text output consumes time and a continuous
sequence cannot rule out missed sensor updates. This is a functional check
before the binary transport experiment.
