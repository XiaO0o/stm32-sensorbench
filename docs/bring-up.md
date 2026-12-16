# STM32U5 bring-up record

**2026-12-16 · B-U585I-IOT02A · [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)**

Two clean builds of Zephyr's unmodified `samples/hello_world` produced
identical binary and Intel HEX images on the same Mac. macOS enumerated
ST-LINK and its virtual COM port. The sample has yet to run on this board.

## Build inputs

| Component | Observed version or revision |
| --- | --- |
| Host | macOS 26.7.3, Apple silicon, zsh 5.9 |
| Build tools | Git 2.54.0, CMake 4.5.1, Ninja 1.13.2, DTC 1.8.1, gperf 3.0.3 |
| Virtual environment | Python 3.12.16, pip 26.2.2, west 1.5.0, pySerial 3.5 |
| [Zephyr v4.5.0](https://github.com/zephyrproject-rtos/zephyr/commit/41d10b59730406bbab4ca9f1fbbe9e96aafb4966) | `41d10b59730406bbab4ca9f1fbbe9e96aafb4966` |
| CMSIS 6 | `1c1840af7a7e757d6e2fec3ddb0e5ce0dfcc93c8` |
| STM32 HAL | `c9550199186236d610092f4005f8c9bae2a6bfcf` |
| Zephyr SDK | 1.0.1, GNU `arm-zephyr-eabi`, GCC 14.3.0 |

## Reproduce the sample on macOS

Use an empty working directory outside SensorBench. The setup below assumes
Apple's command line tools, Homebrew in `/opt/homebrew`, and both
`/opt/homebrew/bin` and the directory containing gperf on `PATH`.
The first block installs host dependencies and creates a separate west workspace.
Run each line in order, checking that it succeeds before continuing.

```sh
/opt/homebrew/bin/brew install python@3.12 cmake ninja dtc
/opt/homebrew/bin/python3.12 -m venv --prompt sensorbench-zephyr zephyrproject/.venv
source zephyrproject/.venv/bin/activate
python -m pip --require-virtualenv install west==1.5.0
west init --mr v4.5.0 -o=--depth=1 zephyrproject
cd zephyrproject/zephyr
west update --narrow -o=--depth=1 cmsis_6 hal_stm32
python -m pip --require-virtualenv install -r scripts/requirements-base.txt
python -m pip check
west sdk install --version 1.0.1 --install-base ../.. --gnu-toolchains arm-zephyr-eabi
```

The SDK registers with CMake. For this run, it occupied the sibling directory
`zephyr-sdk-1.0.1` alongside `zephyrproject`. The installer skipped optional
macOS host tools. CMake found the Arm compiler and Homebrew DTC. Both builds
completed without ccache.

From the Zephyr source root with the virtual environment active, use a
dedicated `build` directory. The pristine option clears prior build outputs.

```sh
west build -p always -b b_u585i_iot02a -d build samples/hello_world
test -s build/zephyr/zephyr.elf
shasum -a 256 build/zephyr/zephyr.bin
```

## Evidence from this host

| Check | Result |
| --- | --- |
| Clean build | Exit 0, target `b_u585i_iot02a/stm32u585xx`, Cortex-M33 |
| Linker report | 17,020 B flash, 4,192 B RAM for the upstream sample |
| ELF | 540,244 bytes with debug data, 32-bit little-endian Arm executable, `main` present |
| Load image | 17,020 bytes. Decoded HEX matched BIN starting at `0x08000000`. The reset vector matched ELF entry `0x08000995`. |
| Repeat | Same command with a second empty output directory. Both BIN files matched byte for byte, as did both HEX files. |

**SHA-256 of both BIN files**

```text
681aea0c8f544e39fe16e7730cd381bb5e539a09bb1e0afe1eb87ef518b0c827
```

The hash describes this host and toolchain. Other tool versions may produce
different images. The linker figures describe the sample's static footprint.
Runtime memory use and sensor timing have yet to be measured.

## Configuration and hardware checks

The generated `build/zephyr/zephyr.dts` selects USART1 at 115200 baud
(PA9/PA10). It places `ism330dhcx@6b` on I2C2 (PH4/PH5) with a data-ready
line on PE11. Verify the sensor ID on hardware separately.

Before connecting USB, check the unpowered board against
[ST UM2839, sections 7.2 and 7.4.2](https://www.st.com/resource/en/user_manual/um2839-discovery-kit-for-iot-node-with-stm32u5-series-stmicroelectronics.pdf#page=15).
Use the factory JP4 position 1–2 and fitted JP3. Do not connect a computer
with JP4 in charger position 7–8. Use a data-capable Micro-B cable at CN8.

### USB enumeration on macOS

Run both checks with the virtual environment active before and after
connecting CN8. Neither command opens the serial port or writes to flash.

```sh
ioreg -p IOUSB -w 0
python -m serial.tools.list_ports 'usbmodem'
```

| Observation on 2026-12-16 (Ottawa time) | Before connection, 18:30 | After connection, 18:42–18:43 |
| --- | --- | --- |
| USB device | No ST-LINK entry | STMicroelectronics STLINK-V3, VID `0483`, PID `374e` |
| Virtual COM port | No USB modem port | One port, `/dev/cu.usbmodem1103`, with matching VID and PID |

The USB registry and pySerial reported the same vendor and product IDs.
For this probe, `python -m serial.tools.list_ports '0483:374e'` returned
one port. macOS also exposed `/dev/tty.usbmodem1103` as the dial-in path
for the same port. Rediscover the device after reconnecting. Its path may
change, and multiple probes can share the same USB identifiers.

### Pending hardware checks

USB enumeration verifies the host connection to the probe. Communication
with the STM32U5 over SWD, boot output at 115200 8N1 and the IMU identity
remain unverified. No firmware was flashed during this check.

The STM32CubeProgrammer CLI was absent from the checked PATH and default
macOS install locations. The generated `build/zephyr/runners.yaml` selects
`stm32cubeprogrammer` with `--erase`. This Zephyr runner requests a full
erase. Before flashing, verify the target and build directory and preserve
any factory firmware that needs to be retained.
