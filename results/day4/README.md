# Six-axis motion check · December 19, 2026

The ISM330DHCX responded to a flip and to rotation about the board normal.
The observed MCU fetch rate was **55.25 Hz** in all three windows, about
6.3% above the nominal 52 Hz setting. Exact rate agreement is unresolved.
These observations cover one board and one boot of the text-output build.

## Setup and provenance

- [Issue #3](https://github.com/XiaO0o/stm32-sensorbench/issues/3), B-U585I-IOT02A
  (MB1551-U585AI-D01), Zephyr v4.5.0, Mac and ST-LINK V3 over CN8.
- [Build, flash and column definitions](../../firmware/imu_sample/README.md).
  The sensor uses I2C2 at address `0x6B`. The firmware polls both ready
  flags and records MCU microseconds immediately after a successful fetch.
  Native sensor axes are retained. No axis remapping or bias subtraction.
- BIN SHA-256 `90187df5dc096eb45289ec3114d8e2c3494c1883a3c452eff0fbea481f0ccd2a`.
  CubeProgrammer wrote 25,508 bytes at `0x08000000` under reset at 1000 kHz,
  verified the image and reset the MCU. It reported erasing sectors 0–3.
- [Boot capture](boot.raw) contains the register readback `CTRL1_XL=0x38`
  and `CTRL2_G=0x34` (52 Hz, ±4 g and ±500 degrees/s). The first sample
  reported 39.199219 m/s² on every acceleration axis. This startup
  anomaly is preserved. None of the 277 boot samples enter the motion windows.

## Capture and selection

With the board running, open the ST-LINK port at 115200 8N1 for each
pose. Clear the host input buffer, then save incoming bytes unchanged for
about 13 s. The original captures include incomplete records. On reopening
the port we observed old sequences followed by a jump into the current
stream. We retained the files exactly as received.

| Capture | Port opened (EST) | Excluded prefix, one-based lines | Window in MCU µs, end exclusive | Included sequences |
| --- | --- | --- | --- | --- |
| [Tilted, held still](still.raw) | 17:28:16.751 | None | [45345435, 55345435) | 2505–3056 |
| [Flipped, held still](flipped.raw) | 17:29:50.572 | 1–8 | [139116535, 149116535) | 7686–8237 |
| [Alternating Z rotation](rotation.raw) | 17:30:58.178 | 1–14 | [206662935, 216662935) | 11418–11969 |

The flipped prefix includes six old rows and two malformed lines.
The rotation prefix includes twelve old rows and two malformed lines,
one with non-ASCII bytes. Those prefixes predate the first complete
current records (sequences 7630 and 11362). No missing data were filled.
For each run, wait 1 s from the first complete current row, then take
10 s by MCU time. Each window contains 552 rows and 551 consecutive pairs.
The read-error counter stayed at zero. No sequence gaps occurred **within**
these windows. The independent port opens are not a continuous recording.

## Motion and timing

| Pose | Mean acceleration XYZ (m/s²) | Mean acceleration magnitude (m/s²) | Mean angular speed (rad/s) |
| --- | --- | ---: | ---: |
| Tilted | +4.041, −2.971, +8.688 | 10.032 | 0.0140 |
| Flipped | −0.694, +0.050, −9.706 | 9.731 | 0.0142 |
| Rotating | −0.013, +0.074, +9.881 | 9.926 | 0.7195 |

The first support was tilted. The two resting acceleration magnitudes
were within 0.23 m/s² of 9.81 m/s², and Z reversed sign after the flip.
While rotating, Z angular velocity ranged from −1.417 to +1.328 rad/s.
The root-mean-square angular velocities were 0.111, 0.231 and 0.757 rad/s
for X, Y and Z. Z dominated, with some off-axis motion. These checks
support the units and axis response. They do not calibrate the sensor.

| Pose | Mean Δt (ms) | 1000 / mean Δt (Hz) | P95 absolute error (ms) | Max absolute error (ms) |
| --- | ---: | ---: | ---: | ---: |
| Tilted | 18.0982 | 55.2542 | 1.6308 | 1.7308 |
| Flipped | 18.0980 | 55.2547 | 1.5308 | 1.5308 |
| Rotating | 18.0987 | 55.2525 | 1.6308 | 1.7308 |

Absolute errors use the planned period of 1000/52 ms and nearest-rank
P95. No eligible interval exceeded twice that period. Each window contains
55.2 delivered rows/s when divided by the fixed 10 s duration. The table
instead estimates fetch cadence from the time between the first and last
sample. Neither measure independently establishes the sensor clock rate.

The [ISM330DHCX datasheet, section 9.52](https://www.st.com/resource/en/datasheet/ism330dhcx.pdf#page=79)
describes a device-specific ODR estimate using `INTERNAL_FREQ_FINE`.
That register was not captured. Compare it with an independent clock
reference before attributing the offset to any one cause. Retain the
nominal reference for the planned comparison. This check did not measure
binary UART performance or prove that every physical update was captured.

## Recheck the recorded data

From this directory, verify the four files before running the standard
library script. Prefix lengths apply only to these captures.

```sh
shasum -a 256 -c SHA256SUMS
python3 check.py
```
