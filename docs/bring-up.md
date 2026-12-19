# STM32U5 bring-up record

**2026-12-16 to 2026-12-19 · B-U585I-IOT02A · [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)**

Two clean builds of Zephyr's unmodified `samples/hello_world` produced
identical binary and Intel HEX images on the same Mac. macOS enumerated
ST-LINK and its virtual COM port. The board printed Hello World after
reset. The onboard IMU still needs a physical identity check.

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
The 16 KiB verified on December 18 covered only the first two. Keep the raw readbacks
outside Git. See the [ST-LINK V3 troubleshooting note](https://community.st.com/stm32-mcus-60/faq-possible-communication-failure-between-stlink-v3-and-some-recent-computers-141999)
for port selection. The root cause on this host remains unconfirmed.

### Mac USB hub retest on 2026-12-19

**Before flashing.** macOS placed STLINK-V3 under a USB 2.1 hub at
480 Mbit/s. One virtual port appeared at `/dev/cu.usbmodem11303` and the
`DIS_U585AI` volume mounted. STM32CubeProgrammer 2.24.0 reported
B-U585I-IOT02A, probe V3J8M3, 3.30 V, ID `0x482` and revision W.

| Hot Plug read, in order | SWD clock | Result |
| --- | --- | --- |
| Capacity at `0x0BFA07A0` | 3300 kHz | `0x0800` (2048 KiB) |
| 16 KiB at the previous failure address `0x08004000` | 3300 kHz | Matched the same range in all full images |
| 2 MiB at `0x08000000`, first read | 3300 kHz | 2,097,152 bytes in 7.709 s |
| Same range, second read | 8000 kHz | 2,097,152 bytes in 4.626 s |
| Same range, third read | 8000 kHz | 2,097,152 bytes in 4.623 s |
| Reconnect and read capacity again | 8000 kHz | `0x0800`, probe still responsive |

The times are CLI-reported read durations. All three images matched
byte for byte and had identical SHA-256 digests. Their first 16 KiB
matched the earlier direct read. These are copies of internal main flash
only. External memory, OTP and option bytes were outside the read range.
Restoring an image has not been tested.

To repeat, set `cli` as above and use a new private directory outside Git.
The `-u` operation reads from the MCU into a local file. Check each exit
status and byte count before comparing files. Keep all images private.

```sh
"$cli" -c port=SWD mode=HOTPLUG freq=3300 -u 0x08004000 0x4000 block-4000.bin
"$cli" -c port=SWD mode=HOTPLUG freq=3300 -u 0x08000000 0x200000 full-3300-a.bin
"$cli" -c port=SWD mode=HOTPLUG freq=8000 -u 0x08000000 0x200000 full-8000-a.bin
"$cli" -c port=SWD mode=HOTPLUG freq=8000 -u 0x08000000 0x200000 full-8000-b.bin
"$cli" -c port=SWD mode=HOTPLUG freq=8000 -r16 0x0BFA07A0 0x2
wc -c full-*.bin
cmp full-3300-a.bin full-8000-a.bin
cmp full-3300-a.bin full-8000-b.bin
shasum -a 256 full-*.bin
```

The virtual port opened and closed at 115200 8N1. Passive listening
received zero bytes in three seconds without a reset or transmitted data.
This initial test did not establish UART data transfer. The experiment
does not isolate the hub from cable or port effects.

### Optional Windows comparison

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

## Hello World on hardware

**Passed on 2026-12-19.** The owner used the Mac hub connection and the
verified 17,020-byte image. The generated `build/zephyr/runners.yaml`
selects `stm32cubeprogrammer` with `--erase`, which requests a full erase.
The direct command below replaced the original program. Before repeating
it, verify the target, build and backup. Open the enumerated ST-LINK
virtual port at 115200 8N1 before reset to capture the one-time greeting.

This is the command used from the parent of `work/` with `cli` set above.
For subsequent tests on this setup, use `freq=1000` based on the readbacks
below.

```sh
"$cli" -c port=SWD mode=UR freq=8000 -w work/zephyrproject/zephyr/build/zephyr/zephyr.bin 0x08000000 incremental -v -rst
```

All three compared sectors differed. CubeProgrammer fell back to legacy
programming, reported erasing sectors 0 through 2, printed
`Download verified successfully` and performed a software reset.
At 13:43:01 EST, the host received both lines on `/dev/cu.usbmodem11303`.

```text
*** Booting Zephyr OS build v4.5.0 ***
Hello World! b_u585i_iot02a/stm32u585xx
```

This verifies board-to-host UART output after reset. Host-to-board
commands and continuous sampling remain untested.

### Independent readback after boot

| Hot Plug SWD clock | Observation with Hello World installed |
| --- | --- |
| 8000 kHz | CLI reported 47.7793 MiB and a successful 2 MiB read. The image bytes differed from the build. |
| 3300 kHz | CLI reported 8.75 MiB, capacity register returned `0x2300`, and a 24 KiB read differed from the build. |
| 1000 kHz | Capacity returned `0x0800`. Two 2 MiB reads matched byte for byte (17.202 s and 17.209 s). |

Both 1000 kHz captures matched the BIN through `0x0800427B`. The rest of
page 2 was `0xFF`. Every byte from `0x08006000` to `0x081FFFFF` matched
the pre-flash backup. Only pages 0–2 changed. Reject the two higher-speed
captures for backup purposes. The cause of the inconsistent reads is open.

To reproduce from a fresh private directory, use the same `cli` variable.
Check the capacity, file sizes and contents even if the CLI reports success.

```sh
"$cli" -c port=SWD mode=HOTPLUG freq=1000 -r16 0x0BFA07A0 0x2
"$cli" -c port=SWD mode=HOTPLUG freq=1000 -u 0x08000000 0x200000 full-1000.bin
"$cli" -c port=SWD mode=HOTPLUG freq=1000 -u 0x08000000 0x200000 full-1000-repeat.bin
wc -c full-1000*.bin
cmp full-1000.bin full-1000-repeat.bin
```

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

**Hardware result pending.** The diagnostic image will replace Hello
World. At 115200 8N1, capture the actual bus,
address, register, response and verdict on the board. A pass requires a
successful read of register `0x0F` returning `0x6B` on I2C2 at address
`0x6B`. Do not use the simulated results as a hardware reading.
