# Binary control on hardware · December 21, 2026

The [control builds](../../firmware/imu_stream/README.md#binary-control) use
USART1 at 115200 8N1 on a B-U585I-IOT02A. The [test](../../host/check_control.py)
closes the host serial port for 0.5 s while acquisition is running. The
board stays powered. These checks cover [Issue #13](https://github.com/XiaO0o/stm32-sensorbench/issues/13).

Both variants returned 15 matching replies each and ended in IDLE. During
each observed idle interval after STOP, no IMU data followed the reply.
Every verified byte belonged to a CRC-valid data frame or control reply.
The live [A log](a/replies.txt) and [B log](b/replies.txt) list the
snapshots in wire order. The tests used Zephyr v4.5.0, SDK 1.0.1,
ST-LINK V3J8M3 and CubeProgrammer 2.24.0 under reset at 1000 kHz.

| Build | Flash (B) | Linked RAM (B) | First STOP count | Peak buffered frames |
| --- | ---: | ---: | ---: | ---: |
| A, synchronous | 26,964 | 7,064 | 46 | No queue |
| B, queued | 27,232 | 8,464 | 45 | 1 of 4 |

The host scheduled commands at different instants relative to sampling.
The one-sample difference at STOP cannot establish a performance difference.

## Synchronous A

CubeProgrammer 2.24.0 verified the 26,964-byte image at 0x08000000
and reset the target. The BIN SHA-256 was
`7528f241a396c8c6afa5a5686d67e533174ec4b1fef40c2516c94635187b1f02`.

All 15 complete requests had matching [replies](a/summary.json).
Opcode 0xFF returned result 1 in both states. A damaged START and a
truncated START produced no replies. The next STATUS still reported
IDLE with zero reads. A repeated START preserved the running state.
STOP, repeated STOP and STATUS each reported 46 reads and 46 sends.
After restart the next sample had sequence 46.

| Connection | RX bytes | Excluded prefix | Verified sample sequences | Replies |
| --- | ---: | ---: | --- | ---: |
| [First](a/first-rx.bin) | 3,504 | 0 | 0–60 | 12 |
| [Reopened](a/reopen-rx.bin) | 899 | 35 | 90–104 | 3 |

Boot ID 2546221742 stayed constant. Between the last STATUS before close
and the first matching STATUS after reopen, the send count advanced from
61 to 90. The 29 intervening sends fall outside the verified windows.
Both windows had consecutive sequences and zero CRC errors. The final
STOP and STATUS reported IDLE, 105 reads and 105 completed sends. All
reported device error and drop counters were zero.

## Queued B

The 27,232-byte control image passed programming verification at 0x08000000.
The BIN SHA-256 was
`aa25816e98cb3740d6e1fdfaf1f753d852ce84b74399fa509c64eebdb52e4ab1`.
Queue stress mode was off.

The [snapshots](b/summary.json) show the same invalid-command behavior
as A, with no acquisition after the bad CRC or partial START. The first
STOP, repeated STOP and STATUS each reported 45 reads and sends. The
next START resumed at sequence 45. The boot ID remained 2863254749.

| Connection | RX bytes | Excluded prefix | Verified sample sequences | Replies |
| --- | ---: | ---: | --- | ---: |
| [First](b/first-rx.bin) | 3,504 | 0 | 0–60 | 12 |
| [Reopened](b/reopen-rx.bin) | 894 | 30 | 90–104 | 3 |

The 76 validated samples and 29 sends between STATUS boundaries account
for all 105 reported sends. The prefix belongs to the unverified interval.
The final STOP and STATUS reported 105 reads and 105 sends with zero
drops, read errors, conversion failures and timeouts. The buffered peak
of one proves a slot was used. It cannot establish queue occupancy at
the instant STOP arrived. This run did not force a full queue during STOP.

## Offline checks

The [QEMU suite](../../firmware/imu_stream/README.md#build-and-check)
passed nine tests across encoding, queuing and control. The
[host tests](../../tests/test_control.py) include synthetic A and B
traces, stale replies, a reboot and modified records. The full host
suite passed 51 tests plus the separate 13-vector check. The earlier
[Day 8 captures](../day8/README.md#reproduce-the-checks) replayed as
828 normal and 416 overload frames. Those streams contain no commands.

## Reproduce

Check the original firmware input hashes and rebuild the exact control
images at [revision a9feb52](https://github.com/XiaO0o/stm32-sensorbench/tree/a9feb52184688e29a677756de03f7e03da373957).
Later revisions add optional benchmark support. The following serial
replays also work with the newer host tools.

For live checks, follow the [host instructions](../../host/README.md#control-check).
After flashing and verifying each image, select the current ST-LINK
serial port. For B use `--variant B` and a fresh directory such as
`captures/control-b`. Each live check expects zero reads after reset.
For offline verification, run from the repository root with the host
environment active. The replay reads the original requests and responses,
including the excluded prefix. Compare its output with the saved summary.

```sh
# Firmware sources at a9feb52 only
shasum -a 256 -c results/day9/firmware.sha256

# Recorded traces at either revision
(cd results/day9/a && shasum -a 256 -c SHA256SUMS)
(cd results/day9/b && shasum -a 256 -c SHA256SUMS)
python -m host.check_control --variant A --run results/day9/a | diff -u results/day9/a/summary.json -
python -m host.check_control --variant B --run results/day9/b | diff -u results/day9/b/summary.json -
```

The raw bytes alone cannot establish the duration of host-side waits.
The test does not exercise USB removal, power loss or performance under load.
