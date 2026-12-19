# STM32U5 bring-up record

**2026-12-16 to 2026-12-19 · B-U585I-IOT02A · [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)**

Two clean builds of Zephyr's unmodified `samples/hello_world` produced
identical binary and Intel HEX images on the same Mac. macOS enumerated
ST-LINK and its virtual COM port, but USB transfers failed on three ports.
Windows returned four identical 2 MiB internal flash images over SWD.
On December 19, the board printed Hello World after a reset with the Mac
connected through a USB hub. The [IMU identity check](#imu-hardware-result)
also passed. Post-boot SWD reads remain inconsistent.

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

## Build evidence from macOS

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

### macOS SWD identification on 2026-12-18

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
silicon. The owner later checked the [board label](#board-revision-and-archive-on-2026-12-18).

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

### Windows readback on 2026-12-18

**Four complete reads matched.** The same board and cable connected
directly to the Windows host at CN8. No external hub was present. The
following checks used Windows 11 x64 build 26300 and PowerShell 7.6.9.
Times are local to Ottawa.

| Layer | Observation |
| --- | --- |
| USB | Intel USB 3.20 host controller, root hub 1, port 12. STLINK-V3 at `0483:374e`, debug interface, COM3 and `DIS_U585AI`. |
| Probe | B-U585I-IOT02A, firmware `V3J8M3`, 3.30 V reported by STM32CubeProgrammer 2.24.0 Win64. |
| Target | Hot Plug returned `0x482`, silicon revision W. Register `0x0BFA07A0` returned `0x0800` KiB (2048 KiB). |
| Option bytes | Display only. `RDP=0xAA` (level 0), `TZEN=0`, `SWAP_BANK=0`. |

At 15:21, before installing CubeProgrammer, a WinUSB check opened and
closed the debug interface once per second for 60 seconds. All 61 sets of
[firmware, mode and voltage queries](https://github.com/pyocd/pyOCD/blob/main/pyocd/probe/stlink/stlink.py)
succeeded. The probe reported 3.296–3.299 V. These requests did not access
the target over SWD. The board was disconnected between sessions.

At 22:16 the board returned on the same port. A transient Windows code 18
on the debug interface cleared during enumeration. All interfaces reported
OK before the first SWD check. The [ST debug and VCP drivers](https://www.st.com/en/development-tools/stsw-link009.html) were version
2.2.0.0. Rediscover the port after reconnection. Avoid sharing instance IDs.

```powershell
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\VID_0483*' } | Format-Table Status, Class, FriendlyName -AutoSize
```

#### Readback procedure and results

Use a new private directory outside Git and one connected probe. The
examples assume the default Windows installation. Run each line separately.
Check the board name and firmware before connecting. In the recorded runs
the CLI also selected the verified probe by serial number, omitted here.

```powershell
$cli = 'C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe'
& $cli -l st-link
& $cli -c port=SWD mode=HOTPLUG freq=3300 -r16 0x0BFA07A0 0x2
```

For each [upload from the target](https://dev.st.com/stm32cube-docs/prog/2.24.0/en/docs/markup/CubeProg_Command_Lines.html)
use a fresh filename. Check the CLI exit code, actual SWD frequency,
device ID and file length. Stop on any error, short read or mismatch.
The first read used this command.

```powershell
& $cli -c port=SWD mode=HOTPLUG freq=3300 -u 0x08000000 0x2000 page0-a.bin
```

Repeat the read in a separate CLI process and compare the files byte for
byte before increasing the range. The table lists the start address and
the byte count passed to `-u` in each pair of runs.

| SWD (kHz) | Start | Bytes requested | Result |
| ---: | --- | ---: | --- |
| 3300 | `0x08000000` | `0x2000` | Two 8 KiB reads matched. |
| 3300 | `0x08000000` | `0x4000` | Two 16 KiB reads matched, including the first page. |
| 3300 | `0x08004000` | `0x4000` | Two 16 KiB reads matched at the address where the Mac transfer failed. |
| 3300 | `0x08000000` | `0x200000` | Two full reads matched. CLI elapsed times were 7.83 s and 7.94 s. |
| 8000 | `0x08000000` | `0x200000` | Both full reads matched the 3300 kHz image. Each CLI run took about 4.84 s. |

All ten flash reads exited with status 0. Each full file was 2,097,152 bytes.
All four matched byte for byte and had the same SHA-256 digest. Each
short read matched its range in the full image. After each full read,
the probe still reported its board and firmware, and the target returned
the same device ID and capacity. The files and checksum list stay private.

The Windows tests did not reproduce the Mac failures at either speed.
The host, USB controller and software stack changed together. These
results cannot isolate a cause or establish long-term reliability.
Keep the cable fixed when comparing ports where possible. If both cable
and hub change, record both changes.

### Board revision and archive on 2026-12-18

The owner read `MB1551-U585AI-D01` from the physical board label.
[ST UM2839, sections 10.1–10.3](https://www.st.com/resource/en/user_manual/um2839-discovery-kit-for-iot-node-with-stm32u5-series-stmicroelectronics.pdf#page=43)
identifies `MB1551` as the board reference, `U585AI` as the mounting variant,
`D` as the PCB revision and `01` as the assembly revision. The MCU silicon
revision W was measured separately over SWD.

The private archive outside Git contains the four full images, six partial
reads, the original SHA-256 manifest and a verification guide. All eleven
copied files matched their sources byte for byte. Rechecking the archive
confirmed all ten data hashes and all six partial ranges. The original
captures and the archive reside on different partitions of the same disk.
A second copy on independent storage is pending. Verify it against the
original checksums after copying.

The primary image covers internal main flash from `0x08000000` through
`0x081FFFFF` inclusive. It preserves the contents present before SensorBench
programming. Its factory provenance and restorability remain unverified.
The image excludes [external flash and EEPROM](https://www.st.com/en/evaluation-tools/b-u585i-iot02a.html),
OTP, option bytes and probe firmware.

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

To repeat on the Mac, set `cli` as in the [macOS SWD check](#macos-swd-identification-on-2026-12-18)
and use a new private directory outside Git.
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

## Hello World on hardware

**Passed on 2026-12-19.** The owner used the Mac hub connection and the
verified 17,020-byte image. The generated `build/zephyr/runners.yaml`
selects `stm32cubeprogrammer` with `--erase`, which requests a full erase.
The direct command below replaced the original program. Before repeating
it, verify the target, build and backup. Open the enumerated ST-LINK
virtual port at 115200 8N1 before reset to capture the one-time greeting.

The owner ran this command in macOS zsh from the parent of `work/` using
the [macOS CLI path](#macos-swd-identification-on-2026-12-18).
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

### IMU hardware result

**Passed on 2026-12-19 at 14:17:14 EST.** The Mac detected one
B-U585I-IOT02A on the hub. Before programming, the capacity register
returned `0x0800` (2048 KiB) at 1000 kHz. The diagnostic devicetree
placed `ism330dhcx@6b` on I2C2. The image matched the SHA-256 above.

This command replaces Hello World. Verify the target, backup and build
first. Start listening at 115200 8N1 on the enumerated ST-LINK virtual
port before resetting the board. From the parent of `work/`, with the
[macOS CLI path](#macos-swd-identification-on-2026-12-18) set in zsh,
the owner ran the following command.

```sh
"$cli" -c port=SWD mode=UR freq=1000 -w work/day3-imu-id/zephyr/zephyr.bin 0x08000000 incremental -v -rst
```

CubeProgrammer reported that all compared sectors differed, fell back
to legacy programming and erased sectors 0–2. It wrote 19,776 bytes,
reported `Download verified successfully` and performed a software reset.
The host received these lines on `/dev/cu.usbmodem11303`.

```text
*** Booting Zephyr OS build v4.5.0 ***
ISM330DHCX I2C2 addr=0x6B reg=0x0F
WHO_AM_I=0x6B expected=0x6B
PASS: ISM330DHCX identity matched
```

The first `0x6B` selects the device. The driver successfully read one byte
from register `0x0F` and the returned value matched the expected ID.
This check did not exercise acceleration, angular velocity, data-ready
interrupts or sample timing.

### IMU readback comparison

With the same diagnostic installed, the Mac read the first three flash
pages at 1000 kHz over the same USB hub. Both commands reported a
successful transfer of 24,576 bytes. Only one capture passed comparison.

| Connection mode | Reported capacity | First 19,776 bytes | Remaining 4,800 bytes |
| --- | --- | --- | --- |
| Hot Plug after boot | 899 KiB | Mismatch against BIN | Not all `0xFF` |
| Under Reset | 2 MiB | Byte-for-byte match | All `0xFF` |

Reject the Hot Plug capture for backup purposes. Separate Hot Plug reads
of the capacity register returned `0xF383` at actual SWD clocks of 200,
1000 and 3300 kHz, in conflict with the pre-flash value of `0x0800`.
The earlier matching 2 MiB reads used Hello World. This comparison
covered only the first three pages and does not establish the root cause.

To repeat, listen on the enumerated port at 115200 8N1. Use the
[macOS CLI path](#macos-swd-identification-on-2026-12-18) and a fresh
private directory outside Git. The second command resets the target.
Neither command programs flash.

```sh
"$cli" -c port=SWD mode=HOTPLUG freq=1000 -u 0x08000000 0x6000 pages.bin
"$cli" -c port=SWD mode=UR freq=1000 -u 0x08000000 0x6000 pages-ur.bin -rst
```

At 14:21:06 EST, the second boot produced the same four UART lines as
the first, including `WHO_AM_I=0x6B expected=0x6B`. Both observed boots
passed the identity check. The UART timestamps came from the host.

## Windows build verification on 2026-12-18

Both Windows builds produced the same BIN digests as the corresponding
macOS builds. Each used a new build directory outside the repository.
Neither image was flashed during the December 18 Windows checks.

| Input | Verified on Windows 11 x64 build 26300 |
| --- | --- |
| Shell and version control | PowerShell 7.6.9, Git 2.53.0.windows.1, GitHub CLI 2.108.0 |
| Host tools | CMake 4.4.4, Ninja 1.13.2, DTC 1.6.1, gperf 3.1, Wget 1.25.0, 7-Zip 26.00 |
| Virtual environment | Python 3.12.10, west 1.5.0, pySerial 3.5. All 20 applicable base requirements passed, including windows-curses. |
| Source | Zephyr v4.5.0, CMSIS 6 and STM32 HAL at the exact commits in [Build inputs](#build-inputs). The IMU application used SensorBench commit `f6c26a7`. |
| Toolchain | Zephyr SDK 1.0.1, GNU Arm `arm-zephyr-eabi-gcc` 14.3.0. The installer skipped the optional Windows host tools step. Both builds located the compiler and DTC. |

### Reproduce on Windows

The commands below record the setup on a host with Git and 7-Zip already
on PATH. Follow the [v4.5.0 Windows prerequisites](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/doc/develop/getting_started/index.rst).
The existing SensorBench checkout is at `D:\CodeX\stm32-sensorbench`.
Run each line separately in PowerShell and verify the result before moving
on. Use the setup block only for a new workspace.

```powershell
winget install --source winget --exact Python.Python.3.12 Kitware.CMake Ninja-build.Ninja oss-winget.gperf oss-winget.dtc JernejSimoncic.Wget
py -3.12 -m venv --prompt sensorbench-zephyr C:\sb\zephyrproject\.venv
C:\sb\zephyrproject\.venv\Scripts\python.exe -m pip --require-virtualenv install west==1.5.0
C:\sb\zephyrproject\.venv\Scripts\python.exe -m west init -m https://github.com/zephyrproject-rtos/zephyr --mr v4.5.0 -o=--depth=1 C:\sb\zephyrproject
Set-Location -LiteralPath C:\sb\zephyrproject\zephyr
..\.venv\Scripts\python.exe -m west update --narrow -o=--depth=1 cmsis_6 hal_stm32
..\.venv\Scripts\python.exe -m pip --require-virtualenv install -r .\scripts\requirements-base.txt
$env:Path = 'C:\sb\zephyrproject\.venv\Scripts;' + [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
..\.venv\Scripts\python.exe -m west sdk install --version 1.0.1 --install-base C:\sb --gnu-toolchains arm-zephyr-eabi
```

For an existing workspace, start here. The PATH assignment affects the
current PowerShell process only. It makes the virtual environment and
newly installed tools available without changing the execution policy.
The build commands reuse their named directories on subsequent runs.

```powershell
Set-Location -LiteralPath C:\sb\zephyrproject\zephyr
$env:Path = 'C:\sb\zephyrproject\.venv\Scripts;' + [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
..\.venv\Scripts\python.exe -m pip check
..\.venv\Scripts\python.exe -m west build -b b_u585i_iot02a -d C:\sb\build\day3-hello samples\hello_world -o=-j6
..\.venv\Scripts\python.exe -m west build -b b_u585i_iot02a -d C:\sb\build\day3-imu-id D:\CodeX\stm32-sensorbench\firmware\imu_id -o=-j6
Get-FileHash -Algorithm SHA256 -LiteralPath C:\sb\build\day3-hello\zephyr\zephyr.bin
Get-FileHash -Algorithm SHA256 -LiteralPath C:\sb\build\day3-imu-id\zephyr\zephyr.bin
```

| Build | Exit | Flash | RAM | BIN SHA-256 |
| --- | ---: | ---: | ---: | --- |
| Upstream Hello World | 0 | 17,020 B | 4,192 B | `681aea0c8f544e39fe16e7730cd381bb5e539a09bb1e0afe1eb87ef518b0c827` |
| SensorBench IMU identity | 0 | 19,776 B | 4,360 B | `ed7c15bcaeb8f20bed65d2cde9e6abcc1cfe2d1b43279a688052a84b51d8db68` |

For both builds, the CMake cache identified the expected source directory,
compiler and SDK. Each Arm ELF contained `main` and its entry matched the
reset vector. Decoding each HEX with `0xFF` gap fill reproduced its BIN.
Zephyr's device tree parser confirmed USART1 at 115200 baud, I2C2,
`ism330dhcx@6b` and PE11. These checks validate configuration and image
generation only. Both generated runner files still request a full erase.
No flash or reset command was run during the Windows checks.
