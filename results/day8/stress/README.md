# B overload check · December 20, 2026

The [test-only sender gate](../../../firmware/imu_stream/README.md#overflow-check)
released four dequeues after every eight offers. The producer continued to
number fresh samples. **All 104 received groups retained the first four
sequence numbers of each group of eight, in order.** This run deliberately
overloads the queue. Keep it separate from normal B and the planned A/B trials.

## Serial window

The [15-second host recording](summary.json) contains 19,968 [raw bytes](raw.bin)
from boot 2258630279. All 416 frames passed CRC. No bad header, truncated
candidate or restart was observed. The MCU timestamps span 18,679,333 to
33,646,433 µs (14.9671 s). The receiver preserved arrival order.

| Received sequence numbers | Missing before the next group |
| --- | --- |
| 1032–1035 | 1036–1039 |
| 1040–1043 | 1044–1047 |
| 1048–1051 | 1052–1055 |
| … | … |
| 1848–1851 | 1852–1855 |
| 1856–1859 | Outside the observed span |

104 groups contain 103 boundaries. Each boundary skipped four numbers
for 412 missing numbers between the first and last frame. No gap was
inferred after the last frame. Of 415 adjacent pairs, 312 were consecutive
and 103 were excluded. The 90.1–91.3 ms spans across gaps cover multiple
samples. They cannot establish the timing of the individual missing reads.

## Independent board evidence

After the port closed, the core was briefly halted and resumed. The
[sanitized SWD snapshot](post-capture.txt) covers the entire boot through
inspection. These counters extend beyond the serial recording.

| Counter | Value |
| --- | ---: |
| Completed reads | 2,325 |
| Accepted | 1,164 |
| Dropped on full queue | 1,161 |
| Completed sends | 1,160 |
| Buffered at inspection / peak | 4 / 4 |
| Read, conversion and final-flag errors | 0 each |

At inspection, 290 full cycles and five more samples accounted for
2,325 reads. Each full cycle admitted four and rejected four. The last
five added four accepts and one drop. All 1,164 accepts are accounted for
by 1,160 completed sends and four buffered frames. The counter pattern and
the wire order support drop-newest behavior. A sequence gap alone cannot
identify its cause.

The exact ELF places the 48-byte `stats` at 0x20000398 and `tx_queue` at
0x2000008C. Hot Plug reported an implausible NVM size of 45.2686 MB.
Only RAM was used for diagnostics. Four known words matched the ELF and
the queue fields showed 48-byte items, four slots and a 192-byte buffer.
The separate under-reset programming session reported 2 MB and verified
the 25,752-byte image at 0x08000000 before resetting the MCU.
BIN SHA-256 `9055987625887e375d2c72da1a07a9f2ea3e358c898d8fe0bfad50b897cb97c1`.

## Replay

Follow the [two-run replay instructions](../README.md#reproduce-the-checks).
The [checker](../check.py) validates the original byte and CSV
[hashes](SHA256SUMS), retention order, timing exclusions and board counters.
