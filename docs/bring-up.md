# STM32U5 bring-up record

**2026-12-16 to 2026-12-18 · B-U585I-IOT02A · [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)**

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

### Devicetree review on 2026-12-18

The table compares the Hello World build's `build/zephyr/zephyr.dts`
with the [VCP pin map](https://www.st.com/resource/en/user_manual/um2839-discovery-kit-for-iot-node-with-stm32u5-series-stmicroelectronics.pdf#page=40)
and [UM2839 section 7.9](https://www.st.com/resource/en/user_manual/um2839-discovery-kit-for-iot-node-with-stm32u5-series-stmicroelectronics.pdf#page=28).
These are configuration checks. The sample does not read the sensor.

| Signal | Generated configuration | Board routing |
| --- | --- | --- |
| Console | `zephyr,console = &usart1`, 115200 baud | PA9 TX and PA10 RX to the ST-LINK virtual COM port |
| IMU bus | `i2c2` enabled with `ism330dhcx@6b` | PH4 SCL, PH5 SDA |
| Data ready | `drdy-gpios` selects GPIOE pin 11 | ISM330DHCX INT1 to PE11 |

The manual lists I2C write and read address bytes `0xD6` and `0xD7`.
Removing the low read/write bit gives the 7-bit address `0x6B` used by
Zephyr. To test the device identity, read register `0x0F` at that address.
The expected byte is also `0x6B`, independently specified in the
[ISM330DHCX datasheet, section 9.11](https://www.st.com/resource/en/datasheet/ism330dhcx.pdf#page=48).
Record the actual byte before declaring a pass.

### Connecting the board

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

On 2026-12-18 the probe reappeared with the same IDs and serial port.
The ST-LINK volume `DIS_U585AI` reported probe firmware `V3J8M3` in
`DETAILS.TXT`.

### SWD identification on 2026-12-18

STM32CubeProgrammer 2.24.0 was installed from ST's macOS Arm package.
The Zephyr runner found the executable at the default location even though
it was absent from the shell's PATH. For this install, run the following
checks in zsh with one probe connected. The CLI may print a probe serial
number. Omit it from shared logs.

```sh
cli=/Applications/STMicroelectronics/STM32Cube/STM32CubeProgrammer/STM32CubeProgrammer.app/Contents/Resources/bin/STM32_Programmer_CLI
"$cli" --version
"$cli" -l st-link
"$cli" -c port=SWD mode=HOTPLUG -ob displ
"$cli" -c port=SWD mode=HOTPLUG -r16 0x0BFA07A0 0x2
```

[Hot Plug](https://www.st.com/resource/en/user_manual/dm00403500-stm32cubeprogrammer-stmicroelectronics.pdf#page=24)
connects without requesting a halt or reset. The initial queries succeeded.

| Check | Observed |
| --- | --- |
| Probe and board | One ST-LINK, V3J8M3, B-U585I-IOT02A |
| SWD | Hot Plug, 8000 kHz, 3.30 V reported by the probe |
| MCU | Device ID `0x482`, STM32U575/STM32U585, Cortex-M33, silicon revision W |
| Main flash | Capacity register `0x0BFA07A0` returned `0x0800` KiB (2048 KiB), consistent with the CLI |
| Option bytes | `RDP=0xAA` (level 0), `TZEN=0`, `SWAP_BANK=0` |

The shared device ID identifies the MCU family. Revision W describes the
silicon. The PCB revision still needs a separate check.

### Backup attempt and USB failure

Reading 2 MiB of internal flash from `0x08000000` failed at the end of
the transfer. The CLI printed `Data read failed`, exited with status 1
and produced no file. A retry requesting 3300 kHz failed during probe
communication with `DEV_USB_COMM_ERR`. The new speed was never confirmed.
The virtual port remained visible. Listing probes returned status 0 but
showed no board name or firmware version. Require both fields and a
successful target read before retrying the backup.

After reconnecting CN8 at 14:38 Ottawa time, macOS still showed the
probe's USB name and IDs. The kernel logged zero bytes returned for the
9-byte configuration descriptor request (`0xe00002ed`). Neither the
virtual port nor the ST-LINK volume reappeared. The CLI reported
`DEV_CONNECT_ERR` with no board name or probe firmware version. This
failure occurred during USB enumeration, before a new SWD session.

Changing to another direct Mac USB-C port restored enumeration and SWD.
At 3300 kHz, the probe reported the same target and 2048 KiB of flash.
An 8 KiB read succeeded but the 2 MiB transfer failed again. On reconnect,
two reads of the first 16 KiB matched. The next read at `0x08004000` failed
and the probe stopped reporting its firmware version. The failure address
alone does not identify a faulty flash page.

On the third direct USB-C port the board, probe and virtual port appeared.
At 3300 kHz, SWD returned device ID `0x482` and revision W. The capacity
query then failed with `Fail to read NVM Size` and a stalled USB pipe.
No flash backup was attempted on that port. A transfer failed even before
the block read, so reducing the transfer size alone did not resolve the issue.

The Hello World HEX spans `0x08000000` through `0x0800427B`, covering
three [8 KiB pages](https://www.st.com/resource/en/datasheet/stm32u585ai.pdf#page=24).
The verified 16 KiB covers only the first two. Keep the raw readbacks
outside Git. See the [ST-LINK V3 troubleshooting note](https://community.st.com/stm32-mcus-60/faq-possible-communication-failure-between-stlink-v3-and-some-recent-computers-141999)
for port selection. The root cause on this host remains unconfirmed.

### Planned Windows comparison

Use the same board, CN8 and, if possible, the same cable. Record the host
OS, USB port, cable, any intervening hub and the actual COM port. This
initial check does not require Zephyr. In native Windows PowerShell, list
present ST devices without printing the full instance IDs.

```powershell
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\VID_0483*' } | Format-Table Status, Class, FriendlyName -AutoSize
```

Check Device Manager for unknown USB devices or driver warnings if the list
is empty. Follow [ST's STLINK-V3 driver guidance](https://www.st.com/en/development-tools/stsw-link009.html)
if needed. A COM port only establishes enumeration of the serial interface.
Verify the board name and probe firmware, then repeat the SWD identity and
capacity checks in Hot Plug mode. Compare independent reads of the same
flash range and record byte counts, errors and whether the probe still
responds. Keep readback files and serial numbers private.

If the same board and cable work reliably on Windows, the Mac connection
path warrants further investigation. Changing both cable and hub in a
later test cannot isolate which change affected the result.

### Pending hardware checks

There is no complete backup yet. No erase, flash or option-byte write was
requested. Boot output at 115200 8N1 and the IMU identity remain unverified.

The generated `build/zephyr/runners.yaml` selects
`stm32cubeprogrammer` with `--erase`. This Zephyr runner requests a full
erase. Before flashing, verify the target and build directory and preserve
any factory firmware that needs to be retained.

## IMU identity diagnostic

The [diagnostic](../firmware/imu_id/src/main.c) runs once on boot. It
uses Zephyr's I2C driver directly so it can report the raw identity byte.
The sensor subsystem stays disabled for this check. No sensor settings
are written. A build assertion checks the bus, and the 7-bit address
comes from the board's devicetree.

For the local layout, the checkout is under `outputs/stm32-sensorbench`
and the west workspace is under `work/zephyrproject` in the same parent
directory. From `work/zephyrproject/zephyr` with the environment active,
use a separate output directory to preserve the Hello World image.

```sh
west build -b b_u585i_iot02a -d ../../day3-imu-id ../../../outputs/stm32-sensorbench/firmware/imu_id
shasum -a 256 ../../day3-imu-id/zephyr/zephyr.bin
```

The build succeeded with 19,776 B flash and 4,360 B RAM reported by the
linker. The Arm ELF contains `main` and its entry matches the reset vector.
The two HEX segments match the BIN. The BIN pads the four bytes at
`0x08004284–0x08004287` with `0xFF`, as specified by the build.

**Diagnostic BIN SHA-256**

```text
ed7c15bcaeb8f20bed65d2cde9e6abcc1cfe2d1b43279a688052a84b51d8db68
```

A temporary host harness compiled the same `main.c` with simulated I2C
calls. All four cases produced the expected results.

| Simulated condition | Observed behavior |
| --- | --- |
| Controller unavailable | No register read, failure reported |
| Read returned `-EIO` | Error reported without printing an identity byte |
| Register returned `0x42` | Actual byte printed, identity rejected |
| Register returned `0x6B` | Actual byte printed, identity accepted |

**Hardware result pending.** First capture Hello World after reset at
115200 8N1. Then use the diagnostic image and capture the actual bus,
address, register, response and verdict on the board. A pass requires a
successful read of register `0x0F` returning `0x6B` on I2C2 at address
`0x6B`. Do not use the simulated results as a hardware reading.
