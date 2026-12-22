# SensorBench 开发日志

## 2026-12-21 · Day 11 · B 版多频率与稳定性（实测 3/3，本地验收通过，待提交）

- **起点**　用户提前开始 Day 11，创建 [Issue #17](https://github.com/XiaO0o/stm32-sensorbench/issues/17)，从同步的 `main`（`4118931`）创建 `feat/imu-stability`。本阶段尚未提交。按[扩展实验计划](experiment-plan.md#rate-and-stability-extension)，静置、正常发送，26 和 104 Hz 各连续 600 秒，最后选 52 Hz 对照 Day 10 连续测 1,800 秒。各轮先预热 5 秒，单独存档，不拼接中断记录。
- **实现**　[同一份 B 固件](../firmware/imu_stream/README.md#queued-stability-build)只在空闲时用 Zephyr 驱动切换两个通道的输出数据率，核对 CTRL1_XL 和 CTRL2_G 后才回复成功。新增[命令 06、07、08](uart-protocol.md#queued-stability-runs)。采样帧不变，长测报告用原注入间隔字段保存标称频率和实际寄存器值。[主机工具](../host/README.md#rate-and-stability-trials)按配置验证命令、窗口、读回值和统计量，标记可定位的异常。
- **构建**　Zephyr v4.5.0（`41d10b5`）、SDK 1.0.1，按固件说明在仓库外 `work/day11-check.JWrxUjyp/{stability,a,b,qemu}` 构建。长测版 Flash 28,708 B、RAM 9,488 B，BIN SHA-256 为 `3a1b535aceb910d633bf992795eae3ad890d8d0387988515c146c21e96f8e7f4`。三个实板构建通过 ELF、HEX、BIN 和设备树核对。修改共享代码后原 A/B 配置的镜像大小不变但哈希变化，复现旧镜像请用 `4118931`。
- **离线测试**　QEMU Cortex-M3 15 项通过，`python -m pytest -q` 84 项通过，`python tests/uart_vectors.py` 13 组及 `python -m pip check` 通过。额外在内存模拟三个完整标称数据流，核对窗口帧数、有效速率和异常列表。Day 9 两版控制摘要一致，Day 10 归档校验 60 项通过，`python -m host.compare` 回放 12 轮生成的 7 个文件与归档逐字节一致。这些均非 Day 11 实测。
- **烧录前预检**　CubeProgrammer 2.24.0 识别单块 B-U585I-IOT02A，ST-LINK V3J8M3。端口 `/dev/cu.usbmodem1303` 的 STATUS 返回 IDLE、B 版、启动标识 1856848629、累计读发各 21,874，与 Day 10 最后回复一致。记录在仓库外 `work/day11-hardware.syjAut13/before-stability`。
- **烧录与连接**　用户通过 CN8 使用 STM32CubeProgrammer 2.24.0 在复位下以 1000 kHz 写入 `work/day11-check.JWrxUjyp/stability/zephyr/zephyr.bin`（28,708 B）。校验与软件复位成功，重新枚举到唯一 STLINK-V3，端口 `/dev/cu.usbmodem1303`。STATUS 确认 B 版、IDLE、新启动标识 1872307825，计数全为 0。记录位于仓库外 `work/day11-hardware.syjAut13`。按[实验命令](../results/day11/README.md#reproduce-on-hardware)逐轮采集并比较回放，使用 `caffeinate -i` 仅在采集期间阻止闲置睡眠。
- **26 Hz 实测**　[第一轮](../results/day11/runs/01-b-26hz)测量 600 秒，寄存器 0x28、0x24。采集与交付 16,577 帧，27.628 Hz，16,576 个有效间隔，P95 和最大绝对误差均为 3.162 ms，长停顿、队列峰值及各类错误均为 0。STOP 后为 IDLE。独立复算原始字节、序号、时间戳和误差，通过回放及压缩归档校验。
- **104 Hz 实测**　[第二轮](../results/day11/runs/02-b-104hz)测量 600 秒，寄存器 0x48、0x44。采集与交付 66,313 帧，110.522 Hz，66,312 个有效间隔，P95 和最大绝对误差均为 0.715 ms。未观察到长停顿、缺号、重复、CRC 错误、丢弃、读取或转换失败、发送超时。窗口队列峰值为 0，开机累计峰值为 1。STOP 后 IDLE，回放、独立复算及压缩归档核对通过。
- **52 Hz 实测**　[第三轮](../results/day11/runs/03-b-52hz)连续测量 1,800 秒，寄存器 0x38、0x34。采集与交付 99,465 帧，55.258 Hz，99,464 个有效间隔，P95 和最大绝对误差均为 1.931 ms。180 个连续 10 秒窗口各收到 552 或 553 帧。窗口队列峰值 0，未观察到长停顿或错误。最终 STATUS 确认 IDLE，本次启动累计读取和发送各 183,744 帧（包括预热和保护时间）。保留长测版固件。
- **验收**　三轮同一启动标识，合计测量 3,000 秒、182,355 帧、182,352 个有效间隔。各轮均无排除间隔、重启、序号缺口、重复、CRC 错误、读取失败、转换失败、发送超时或队列丢弃。实测速率比标称值高约 6.3%，未独立校准时钟。详见[实测报告与限制](../results/day11/README.md)。没有把三轮当作一次连续 50 分钟测试。
- **归档与复验**　逐轮回放，通过独立字节解析核对双向 CRC、寄存器、六轴、时间戳、序号、计数和误差。15 个归档文件的 SHA-256 核对通过。按[离线复现命令](../results/day11/README.md#offline-reproduction)运行 `python -m host.stability`，原始目录和归档分别重建的两张统计表和 PNG、SVG 逐字节一致，300 个分段与整轮计数相符。新增分段与压缩回放测试后 pytest 共 86 项通过。
- **下一步**　在 Git 根目录检查 `git status -sb` 及 `git diff --cached --stat`，核对内置终端，保持 `feat/imu-stability`。由用户逐步暂存、提交、推送并发起关联 #17 的 PR。未开始 Day 12。

## 2026-12-21 · Day 10 · 52 Hz 对照实验（实测 12/12，已合并）

- **最终同步**　用户提交并推送 `0facb49`，合并 [PR #16](https://github.com/XiaO0o/stm32-sensorbench/pull/16)，[Issue #15](https://github.com/XiaO0o/stm32-sensorbench/issues/15) 已关闭。主分支快进至 `4118931`，文件树与实测代码提交一致。该版本独立重建的两版 BIN、HEX、设备树和配置与实测构建一致。QEMU 13 项、pytest 69 项及 12 轮离线复现通过。以下保留提交前的记录。

- **起点**　用户提前开始 Day 10，创建 [Issue #15](https://github.com/XiaO0o/stm32-sensorbench/issues/15)，从已同步的 `main`（`a9feb52`）创建 `feat/imu-benchmark`。尚未提交或推送。
- **方案**　按[固定顺序](experiment-plan.md#core-hardware-runs)先 A 后 B，组内交替安排正常和延迟。两版各烧录一次，命令选择工况。MCU 预热 5 秒，按采集时间取左闭右开 60 秒窗口，主机多监听约 1 秒。延迟组每成功发送 100 个窗口内数据帧，发送路径请求休眠 40 ms。STOP 排空后回传板端计数、缓冲峰值和注入前后时间戳。
- **构建**　Zephyr v4.5.0（`41d10b5`）、SDK 1.0.1。按[构建说明](../firmware/imu_stream/README.md#timed-comparison)在仓库外 `work/day10-check.JTJmaZkr/{a,b,qemu}` 构建。A 与 B 的 Flash/RAM 分别为 28,012/8,080 和 28,312/9,480 B。ELF、HEX、BIN 与设备树核对通过。每版实验状态占 1,016 B。
- **离线验证**　QEMU 13 项通过。首次 pytest 64 过、1 失败，补齐模拟回绕测试中缺失的发送超时字段后通过，新增串口模拟及回放篡改检查后共 66 项通过。依赖检查、13 组协议样本和 Day 9 双版回放通过。工作命令见[主机说明](../host/README.md#timed-trial)。
- **预检**　识别单块 B-U585I-IOT02A，STLINK-V3 V3J8M3。通过 `/dev/cu.usbmodem1303` 查询到 Day 9 B 版仍处于 IDLE，启动标识 2863254749，读取、发送各 105。记录保存在仓库外 `work/day10-hardware.rUbGbqs1/before-a`。没有将预检或模拟计入实测。
- **A 实测**　用户烧录 `work/day10-check.JTJmaZkr/a/zephyr/zephyr.bin`，28,012 B，复位下 1000 kHz 写入、校验和复位成功。首次查询因审批额度限制未执行，恢复后确认串口并开始。按[采集命令](../host/README.md#timed-trial)使用 `/dev/cu.usbmodem1303` 运行 01–06。启动标识 3776945444，正常、延迟、延迟、正常、正常、延迟。原始目录 `work/day10-hardware.rUbGbqs1`。6 轮逐次停采并回放成功，最终 IDLE。未重刷或重复采集。
- **A 结果**　见[实验报告](../results/day10/README.md)。各正常轮采集和收到 3,315 帧，无长停顿。各延迟轮为 3,283 帧，32 次延迟后各出现 1 个超过 2T 的间隔。累计 19,794 个测量帧，无序号缺口、CRC 错误、读取失败或发送超时。每版按工况取 3 轮中位数。已保存原始数据和无损压缩 CSV，复验解压数据和回放逐字节一致。新增统计分组测试后 pytest 68 项通过。
- **B 实测**　用户烧录 `work/day10-check.JTJmaZkr/b/zephyr/zephyr.bin`，28,312 B，校验、软件复位成功。通过 `/dev/cu.usbmodem1303` 确认启动标识 1856848629。静置完成 07–12（延迟、正常、正常、延迟、延迟、正常），每轮均停采和回放，最终 IDLE，保留 B 版。测量窗口共 19,892 帧。两版各自的启动标识稳定，未重试。实际镜像 SHA-256、工具链和复现命令见[构建记录](../results/day10/README.md#reproduction-on-hardware)。
- **对比**　[12 轮记录](../results/day10/runs.csv)共 39,686 帧，39,674 个有效间隔、0 个排除间隔。测量期各轮读取数、发送数和唯一接收数相同，未观察到丢弃、缺号、重复、读取或转换失败、超时或 CRC 错误。正常组 A/B 的速率中位数均为 55.250 Hz。延迟组分别为 54.717 和 55.250 Hz，超过 2T 的间隔每轮分别为 32 和 0，最大绝对误差的中位数为 25.572 和 1.941 ms。A 的 96 次等待内均无新采样，B 的 99 次等待内每次都有 2 帧，窗口队列峰值为 2/4。两种工况下 B 的 P95 均高 0.600 ms，多占 RAM 1,400 B。未测端到端延迟，序号连续也无法排除读取前漏掉传感器更新。
- **复验**　`python -m pytest -q` 69 项通过，13 组协议样本、依赖检查、Day 9 A/B 回放通过。按[离线复现步骤](../results/day10/README.md#offline-reproduction)校验 60 个归档文件。对原始目录和归档分别运行 `python -m host.compare`，3 份 CSV 和 4 份 PNG/SVG 逐字节一致。临时副本中改动 CSV 或截短 RX 均被拒绝。英文简历初稿保存在已忽略的 `private/resume-day10.md`。
- **下一步**　在 Git 根目录运行 `git status -sb`，核对内置终端和 `git diff --cached --stat`。保持 `feat/imu-benchmark`，由用户逐步暂存、提交、推送并发起关联 #15 的 PR。尚未发布版本或开始 Day 11。

## 2026-12-21 · Day 9 · 控制版实板验收（A、B 通过）

- **最终同步**　用户提交并推送 `4490d3e`，合并 [PR #14](https://github.com/XiaO0o/stm32-sensorbench/pull/14)，[Issue #13](https://github.com/XiaO0o/stm32-sensorbench/issues/13) 关闭。主分支快进至 `a9feb52`，与审查版本文件树一致。独立重建两版 BIN、HEX、设备树和配置与实测构建相同。QEMU 9 项、pytest 51 项及 Day 8、9 回放通过。

- **重连检查**　Mac 重新识别到单块 B-U585I-IOT02A，STLINK-V3 V3J8M3，VID/PID 0483:374e。当前端口是 `/dev/cu.usbmodem1303`。用 `python -m host.capture --port /dev/cu.usbmodem1303 --seconds 2 --out captures/before-a-recheck` 做同类检查，实际目录在仓库外 `work/day9-hardware.AZfl0OB7/before-a-recheck`。启动标识变为 1138247252，序号 3011–3120，110 帧，无 CRC 错误或缺号，末尾 1 个截断前缀。这是烧录前的数据流，不能证明控制命令有效。
- **A 版实板**　用户用 CubeProgrammer 在复位下以 1000 kHz 烧录 26,964 B，校验成功并复位。通过 `python -m host.check_control --variant A --port /dev/cu.usbmodem1303 --run captures/control-a` 运行[控制测试](../host/README.md#control-check)，实际目录为仓库外 `work/day9-hardware.AZfl0OB7/control-a`。启动标识 2546221742，15 条完整请求均收到匹配回复，两个未知操作码返回 1 且状态不变。错误 CRC 和截断 START 均未启动采集。首次 STOP 和重复 STOP 后读数与发送数保持 46，再次启动接续序号。
- **A 版重连**　采集中关闭主机串口 0.5 秒，保持供电。两次 STATUS 间累计发送数从 61 到 90，新回复前排除 35 字节。两个核对窗口分别收到序号 0–60 和 90–104，共 76 帧，无 CRC 错误或窗口内缺号。最终空闲，读数与发送数均为 105。见[实板记录](../results/day9/README.md)。使用 `python -m host.check_control --variant A --run results/day9/a` 回放，摘要逐字节一致，5 个文件的 SHA-256 复核通过。
- **B 版实板**　用户在复位下以 1000 kHz 烧录 27,232 B，CubeProgrammer 校验和复位成功。压力模式关闭。执行 `python -m host.check_control --variant B --port /dev/cu.usbmodem1303 --run captures/control-b`，实际目录为仓库外 `work/day9-hardware.AZfl0OB7/control-b`。启动标识 2863254749，15 条完整请求均收到匹配回复。非法操作码、损坏和截断请求的结果与 A 一致。首次 STOP、重复 STOP 和 STATUS 都报告 45 次读取与发送，重启采集后接续序号 45。确认停采后未观察到迟到帧。
- **B 版重连**　重开串口后启动标识未变，匹配的新 STATUS 前排除 30 字节。两个窗口分别验证序号 0–60 和 90–104，窗口内无 CRC 错误或缺号。两次 STATUS 间 29 次发送在核对窗口外。最终 IDLE，读取与发送各 105，读取错误、转换失败、发送超时、丢弃均为 0。峰值为 1，无法确定 STOP 到达瞬间的队列深度。没有强制满队列停采或断电。
- **复核**　按[验收报告](../results/day9/README.md#reproduce)回放两个版本并逐字节比对摘要。两份现场回复日志与 30 条状态快照一致，每版保存 4 个原始文件、1 份摘要、1 份现场回复日志及 SHA-256。开发板保留 B 控制版，当前空闲。未执行 Day 10 性能对比。
- **下一步**　在仓库根目录运行 `git status -sb` 和 `git diff --cached --stat`。保持 `feat/uart-control` 核对暂存清单、提交和 GitHub 状态，按 Issue #13 进行同步。

## 2026-12-20 · Day 9 · UART 控制协议与离线验证

- **起点**　[Issue #13](https://github.com/XiaO0o/stm32-sensorbench/issues/13)，从 `main` 的 `af63792` 创建 `feat/uart-control`。新增[可选控制配置](../firmware/imu_stream/README.md#binary-control)，默认构建仍上电发送。控制版从 IDLE 开始，用中断接收[13 字节请求](uart-protocol.md#binary-commands)，在完整数据帧之间回复 48 字节。B 等待所有已接收进队的发送尝试结束，包括直接交付的帧。控制回复不计入采样序号或数据发送数。
- **构建**　按固件 README 运行 west build，Zephyr v4.5.0、SDK 1.0.1。控制 A、B 的 Flash/RAM 分别为 26,964/7,064 B 和 27,232/8,464 B。objcopy 未直接识别 HEX，改用 IntelHex 解码 HEX 并从 ELF 独立导出 BIN，两版都与构建 BIN 一致，设备树与 Day 8 正常 B 一致。
- **镜像 SHA-256**　A 为 `7528f241a396c8c6afa5a5686d67e533174ec4b1fef40c2516c94635187b1f02`。B 为 `aa25816e98cb3740d6e1fdfaf1f753d852ce84b74399fa509c64eebdb52e4ab1`。
- **模拟**　QEMU Cortex-M3 运行 Ztest，编码、队列、控制各 3 项通过。`python tests/uart_vectors.py` 通过 13 组样本。`python -m pytest -q` 首次 48 过、3 失败，模拟重连时第一条新 STATUS 前还有一帧，修正累计计数预期和负例后 51 项通过。
- **回放与预检**　按 Day 8 的回放命令复核正常 828 帧、压力 416 帧和 PNG。首次上板预检从 `/dev/cu.usbmodem11303` 只读监听 2 秒，启动标识 1539691378，110 帧，无缺号或 CRC 错误，末尾 1 个截断前缀。尚未测试控制版实板。

## 2026-12-20 · Day 8 · B 版采集与发送分线程（实板功能验收通过）

- **最终同步**　用户提交并推送 `a0559dd`，合并 [PR #12](https://github.com/XiaO0o/stm32-sensorbench/pull/12)，[Issue #11](https://github.com/XiaO0o/stm32-sensorbench/issues/11) 已关闭。主分支快进至 `af63792`，文件树与审查版本一致。独立重建三版固件与原镜像相符，QEMU 6 项、pytest 40 项和两组回放通过。

- **起点**　用户提前开始 Day 8，创建 [Issue #11](https://github.com/XiaO0o/stm32-sensorbench/issues/11)，从已核验的 `main`（`4f56010`）创建 `feat/queued-imu`。
- **实现**　[A、B 共用采集、编码和发送函数](../firmware/imu_stream/README.md)。默认构建 A。B 主线程优先级 0，发送线程优先级 1，栈 1,024 B。两路就绪后读取，fetch 成功后立即打 MCU 时间戳，编码前分配序号。4 × 48 B 队列按值复制，`K_NO_WAIT` 入队，队满只丢新帧，序号不回收。只由采集线程更新接收进队计数、丢弃计数和缓冲峰值。等待中的发送线程可直接接收数据，峰值可能为 0。
- **构建**　Zephyr v4.5.0、SDK 1.0.1。按[构建命令](../firmware/imu_stream/README.md#build-and-check)分别构建 `work/day8-imu-a`、`work/day8-imu-b`、`work/day8-imu-stress`。Flash / RAM 分别为 25,020 / 6,920、25,696 / 8,320、25,752 / 8,336 B。正常 B 增加 1,400 B RAM，含栈 1,024 B、帧缓冲 192 B、线程对象 128 B、队列对象 40 B、计数器 12 B，其余差额 4 B。A 的 BIN、HEX 与 Day 7 一致。三套设备树相同，ELF、HEX、BIN 和填充复核通过。B 和压力版各独立重建一次，BIN、HEX 一致。
- **BIN SHA-256**　正常 B 为 `1d6d9067333d4a13b7a83fe8f4ffee17501b7173a720c3da64da8be06f4be27e`。压力版为 `9055987625887e375d2c72da1a07a9f2ea3e358c898d8fe0bfad50b897cb97c1`。
- **离线测试**　QEMU Cortex-M3 上 3 项编码测试和 3 项队列测试通过。两批各 8 次模拟入队，每批先保留 4 帧再丢 4 帧，排空后可继续入队。另验复制、环形槽位复用和等待线程直接接收。主机依赖检查、13 组协议样本、40 项 pytest 和 Day 7 回放通过。Day 7 源文件哈希按原提交核对。
- **实板预检**　STLINK-V3 V3J8M3，单块 B-U585I-IOT02A。原 Flash 备份校验通过。烧录前在 `/dev/cu.usbmodem11303` 监听 A 版约 2 秒，启动标识 1921926417，先出现序号 1791–1793，偏移 168 处 CRC 错误，随后 592527–592636 连续，末尾有截断。保留于仓库外 `work/day8-hardware.79MXVdEm/before-b`。跨未监听时段的跳号不可直接归因于串口丢包。
- **实板压力测试**　用户烧录压力版，复位下 1000 kHz 写入 25,752 B、校验和复位成功。串口录制 15 秒，启动标识 2258630279，接收 416 帧、104 批，103 处各缺 4 个序号，CRC 错误为 0。录制后暂停读取 RAM，随后恢复。开机累计读取 2,325 次，成功入队 1,164 帧、丢新帧 1,161 次、已发送 1,160 帧、余 4 帧，峰值 4。Hot Plug 容量异常，已核对 RAM 参考值和队列结构。回放原始字节和两份 CSV 一致，[压力报告和复核脚本](../results/day8/stress/README.md)已保存。
- **正常 B 实板验收**　首次命令漏写一层路径，zsh 未启动工具。修正后用户用 CubeProgrammer 复位下 1000 kHz 写入 `work/day8-imu-b` 的 25,696 B 镜像，校验、复位成功。压力开关已关闭。运行 `python -m host.capture --port /dev/cu.usbmodem11303 --seconds 15 --out captures/new-b`（现场数据在仓库外 `work/day8-hardware.79MXVdEm/normal-b`）。启动标识 1539691378。39,755 字节中有 10 个未同步前导字节，序号 908–1735 的 828 帧完整，末尾保留单字节同步前缀。无 CRC 错误、缺号或排除间隔。板端跨度 14.9671 秒，827 个间隔，均值 18.09807 ms，观测频率 55.25452 Hz。相对 52 Hz 标称周期的绝对误差 P95 和最大值均为 1.93077 ms，无超过 2T 的间隔。
- **板端核对**　关闭串口后暂停读取 RAM，已恢复运行。开机至检查时读取、接收和完成发送各 2,083 次，读取错误、转换失败、发送超时、队列丢弃和缓冲峰值均为 0。与等待线程直接接收的路径一致。累计计数与录制窗口分开报告。
- **复现**　按[英文报告](../results/day8/README.md#reproduce-the-checks)回放正常和压力两组数据，运行 `python results/day8/check.py captures/day8`。两组原始字节、各自的两份 CSV 和计数均复核一致，重复生成 PNG 和 SVG 一致。另在临时副本中分别修改正常组 CSV 和压力组原始文件，均触发校验失败。11 个固件构建输入、13 组样本和 40 项 pytest 复测通过。
- **交接**　先在仓库根目录运行 `git status -sb` 和 `git diff --cached --stat`，核对实际提交、推送和 PR 状态，按 Issue #11 完成同步。开发板保留正常 B。只做了功能检查，未开始 Day 9 控制协议或 Day 10 正式 A/B 对比。

## 2026-12-20 · Day 7 · A 版单线程采集与同步发送（已验收）

- **起点**　[Issue #9](https://github.com/XiaO0o/stm32-sensorbench/issues/9) 已核对。用户从 `main` 的 `5606f47` 创建 `feat/sync-imu`。新增[独立应用](../firmware/imu_stream/README.md)，保留原 Day 4 文本固件。
- **设计**　两路数据就绪后读取，板端在 fetch 成功后立即打时间戳，完整样本先编号再编码。固定 48 字节，使用小端序和软件 CRC。关闭控制台和日志。主线程逐字节轮询发送，最后检查 TC。5 ms 超时只适用于最后的 TC 检查。调试计数器和频率修正寄存器读数留在 RAM。
- **离线验收**　Zephyr v4.5.0、SDK 1.0.1、west 1.5.0。用 `west build -b qemu_cortex_m3` 和 `west build -t run` 运行 Ztest，参考帧、字段边界和溢出拒绝共 3 项通过。此处没有模拟真实传感器或 USART1。
- **构建**　在 Zephyr 源码根目录运行 `west build -b b_u585i_iot02a -d ../../day7-imu-a ../../../outputs/stm32-sensorbench/firmware/imu_stream`。Flash 24,044 B，RAM 6,912 B。独立重建 BIN、HEX 一致。最初直接比较 ELF 段发现 8 字节差异，逐节检查确认 24,036 个装载字节一致，另有两处各 4 字节按构建参数填充 0xFF。入口与复位向量一致。BIN SHA-256 为 `d22363f2adf03a0b844aaae3534d31176fba92567a6100a1d534ad747d4ce369`。
- **实板预检**　通过扩展坞连接。单个 B-U585I-IOT02A，STLINK-V3 V3J8M3，1000 kHz Hot Plug 读取 ID 0x482、Rev W、容量 0x0800 KiB。已复核三份旧主 Flash 备份和局部读回的校验值。旧程序在 `/dev/cu.usbmodem11303` 收到 73 条 Day 4 格式文本行，序号 29624–29696，最后一条读错计数为 0。串口已关闭。
- **首次烧录**　用户用 CubeProgrammer 复位下连接，1000 kHz 写入 0x08000000，擦除扇区 0–2，写入校验和软件复位成功。上位机监听 15 秒收到 0 字节，验收未通过。原始记录在仓库外 `work/day7-hardware.ePhwDETz/sync-a/`。
- **故障证据**　Hot Plug 读出的容量和向量异常，未用作镜像校验。采集结束后短暂停核，核对 RAM 已知值和本次 ELF，读取后恢复运行。应用初始化返回 -19，采样和发送均为 0。IMU 驱动初始化错误为 -5，I²C2、USART1 和 RNG 均已就绪。I²C2 驱动记录 `is_arlo=1`，GPIOH 输入快照为 0x10，SCL 高、SDA 低。符合总线未释放的现象，触发原因和具体器件未确认。脱敏读数在同级 `init-v1.txt`。
- **修订版**　[启动时有条件地恢复一次总线](../firmware/imu_stream/README.md#startup-recovery)。在仓库外用临时 C 模拟程序检查启动函数，1,296 种状态组合通过。QEMU 编码测试 3 项、Python 样本 13 组和 pytest 40 项通过。构建目录换为 `work/day7-imu-a-v2`，串口协议仍为 v1。Flash 25,020 B，RAM 6,920 B。独立构建 BIN、HEX 一致，ELF 装载内容及填充复核通过。BIN SHA-256 为 `4040bf540cc9d9b14e2c915af4a21dd74b5a924cab545429492dbb20a250235d`。保留首次镜像。
- **实板复验**　用户写入修订版，CubeProgrammer 报告擦除扇区 0–3、25,020 B 写入校验和软件复位成功。运行 `python -m host.capture --port /dev/cu.usbmodem11303 --seconds 15 --out captures/sync-a-v2`（现场输出目录在仓库外）。[实测报告和复现步骤](../results/day7/README.md)保留首轮失败摘要及本次原始字节。39,745 字节中有 828 个完整帧，同次启动序号 941–1768，板端跨度 14.9665 s。CRC 错误、坏帧头、缺号、排除间隔和超过 2T 的长间隔均为 0。偏移 39,744 只有同步前缀 0xA5，计 1 次截断。
- **诊断限制**　关闭串口后短暂停核，核对 RAM 与本版 ELF，读取后恢复运行。累计读取、完成发送各 2,173 次，读错、转换失败、TC 超时和总线恢复尝试均为 0。不能将启动以来的计数当作采集窗口计数。此次启动未触发恢复，尚无真实故障下恢复成功的证据。
- **时序与回放**　827 个间隔，均值 18.09734 ms，对应 55.25674 Hz。频率修正值 +40，按 ST 公式估算 55.21109 Hz。保留 52 Hz 比较基准，尚未独立测量时钟。用 `python -m host.capture --replay results/day7/raw.bin --out captures/day7-replay` 和 `python results/day7/check.py captures/day7-replay` 复核。原始字节、两份 CSV 和计数相符。另用独立解析逐帧核对 CRC、六轴、时间戳和序号。依赖检查、13 组样本和 40 项 pytest 通过。
- **最终同步**　用户提交并推送 `42b1852`，合并 [PR #10](https://github.com/XiaO0o/stm32-sensorbench/pull/10)，[Issue #9](https://github.com/XiaO0o/stm32-sensorbench/issues/9) 已关闭。Mac 的 main 快进至 [4f56010](https://github.com/XiaO0o/stm32-sensorbench/commit/4f560107d26a9b4b1dc75f1ae6dd384a548a3d42)，与 GitHub 一致。主分支重建的 BIN、HEX 与实测版本一致。QEMU 3 项、13 组协议样本和 40 项 pytest 通过。回放原始数据、两份 CSV 和图表逐字节一致。审查时只在副本中翻转一位，检出 CRC 错误并恢复后续帧。

## 2026-12-19 · Day 6 · Python 上位机与流式解码（已验收）

- **起点**　用户提前启动本阶段，从 `main` 的 `ce56691` 创建 `feat/host-decoder`。
- **环境**　用户在外层目录用 `/opt/homebrew/bin/python3.12 -m venv work/.venv-host` 创建独立环境，用 `work/.venv-host/bin/python -m pip install --only-binary=:all: -r outputs/stm32-sensorbench/host/requirements.txt` 安装依赖。Python 3.12.16、pip 26.2.2，未引入系统或 Zephyr 环境的包。四项[直接依赖](../host/requirements.txt)版本与清单相符，导入和 `python -m pip check` 通过。
- **本地实现**　[上位机](../host/README.md)共用文件回放和串口接收逻辑。先保存原始字节，再校验帧头和 CRC。错误帧从起点后一个字节重新搜索，正常帧消耗 48 字节。超时保留残帧，断开时清空。六轴按 SI 单位导出，间隔按板端时间与连续序号计算。
- **自动化验收**　在仓库根目录使用上位机环境运行 `python tests/uart_vectors.py` 和 `python -m pytest -q`。直接运行 `pytest -q` 初次因导入路径失败，补充 `pytest.ini` 后两个入口均为 38 项通过、0 项失败。覆盖 13 组样本、11 种指定分块、1,300 个单次切分位置、47 个截断前缀和 384 次单比特翻转。9,600 字节的回放复现原始输入和两份 CSV。
- **合成回放**　运行 `python -m host.capture --replay tests/fixtures/uart_v1/sequence.bin --synthetic --out captures/sequence` 和 `python -m host.plot captures/sequence`。输出目录须新建。7 帧产生 6 对相邻记录，其中 2 对可用，间隔 19.231 和 50.000 ms。详见[离线报告](../results/day6/README.md)。
- **串口模拟**　pySerial 软件回环通过。另用 Mac 伪终端跨超时发送 110 字节，在偏移 0 检出 CRC 错误，偏移 31 恢复序号 43，偏移 79 检出残帧。未打开开发板串口，未更改固件，尚无真板二进制传输结论。
- **可视化改进**　参考 [RTSS、NSDI 和 SIGCOMM 的三张论文图](../results/day6/README.md#figure-design)，按到达顺序对齐接收事件和板端间隔，标记排除项、目标周期和长间隔。导出 300 dpi PNG 和 SVG。原始字节和样本 CSV 与改图前逐字节一致。新增两项图表测试后共 40 项通过，仍为合成回放。
- **最终同步**　[PR #8](https://github.com/XiaO0o/stm32-sensorbench/pull/8) 已合并，[Issue #7](https://github.com/XiaO0o/stm32-sensorbench/issues/7) 已关闭。Mac 的 main 快进至 [5606f47](https://github.com/XiaO0o/stm32-sensorbench/commit/5606f47196a2a52faf7c67abcc0597627d3ad8f1)，与 GitHub 一致，文件树与 `af77fcc` 相同。主分支依赖检查、13 组样本和 40 项测试通过。另在 PR 审查时验证 100 种混合异常流随机分块。复现的原始字节、两份 CSV、摘要和 PNG、SVG 与合并前逐字节一致。Day 4 原始记录校验通过。

## 2026-12-19 · Day 5 · UART 二进制数据帧与离线样本

**已验收**　用户从 `main` 的 `4850abc` 创建了 `feat/uart-protocol`。已完成[英文协议](uart-protocol.md)、[样本清单](../tests/fixtures/uart_v1/cases.json)和[离线检查脚本](../tests/uart_vectors.py)。未修改或烧录实板固件。

- **帧格式**　建议的 v1 数据帧为 48 字节，6 字节头、40 字节载荷、2 字节 CRC。多字节整数为小端序。载荷依次为 32 位启动标识、32 位序号、64 位 MCU 微秒时间戳和六个有符号 32 位轴值，轴值以 SI 单位的百万分之一编码。比较时保留连续序号的大间隔，排除跨启动、重连、缺帧和时间异常的间隔。
- **预算**　从 Day 4 三个实验窗口取 1,656 行含 CRLF 的记录，均值 75.36 字节。115200 8N1 和标称 52 Hz 下，文本理论占用 34.02%，二进制理论占用 21.67%。未测二进制传输性能。
- **离线验收**　在 Git 根目录运行 `python3 tests/uart_vectors.py`。13 份合成二进制样本重建后逐字节相同。正常帧的 CRC 为 `0xFAA8`，线上字节为 `A8 FA`。Python 标准库、逐位算法和本机编译的 Zephyr v4.5.0 `crc16_itu_t` 结果一致。仓库外临时 C 测试在 `work/day5-offline.s5wk4cHR/`，主机适配头处理了 Clang 的 `__weak` 宏冲突。校验覆盖区及 CRC 字段逐位翻转共 368 次，均检出。临时副本中单字节损坏和错误的时间间隔预期均触发检查失败。
- **边界**　11 组分块方案已核对长度。整文件样本验证不能代替流式解码测试。Day 6 再按清单逐块送入解码器，验证重同步、事件和 CSV。Day 4 的 55.25 Hz 偏差仍待排查。
- **最终同步**　[PR #6](https://github.com/XiaO0o/stm32-sensorbench/pull/6) 已合并，[Issue #5](https://github.com/XiaO0o/stm32-sensorbench/issues/5) 已关闭。Mac 的 `main` 快进至 [ce56691](https://github.com/XiaO0o/stm32-sensorbench/commit/ce56691be7517d91abb566a9611897cefe4f46cb)，与 GitHub 一致。文件树与审查过的 `f071e72` 相同。
- **离线复测**　合并后运行 `python3 -B tests/uart_vectors.py`，13 组样本、参考帧和 CRC 校验值均通过。审查时在临时副本中检查 47 个截断位置、384 个单比特翻转后接续正常帧的恢复情况，以及 4 个时间边界用例，均通过。以上为整文件测试。
- **回归检查**　固件和 `results/day4` 与 `4850abc` 一致。在 `results/day4` 下运行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B check.py`，4 份文件校验通过，三个窗口各 552 条记录，复算仍约 55.25 Hz。

## 2026-12-19 · Day 4 · 52 Hz 六轴采集

**验收结果**　三组实板运动数据已录完。翻面和绕 Z 轴旋转响应符合预期。两路配置为 52 Hz，板端读取间隔对应约 55.25 Hz，原因未确定。功能分支 `feat/imu-52hz-acquisition` 从 `main` 的 `63385a5` 创建。

- **依赖核查**　用户通过 `west update --narrow -o=--depth=1 hal_st` 补齐驱动依赖。核对 `modules/hal/st` 实际 HEAD 为 `ce795a9b0de623022c17d2ff394587c024aec850`，与 Zephyr v4.5.0 清单一致。
- **实现与构建**　[采集固件和复现命令](../firmware/imu_sample/README.md)。独立构建目录 `work/day4-imu-sample`。生成设备树为 I2C2、地址 `0x6B`，两路 52 Hz，±4 g 和 ±500 °/s。关闭无关传感器后链接报告为 Flash 25,508 字节、RAM 5,592 字节。BIN 与 HEX 匹配，ELF 入口与复位向量一致。BIN SHA-256 为 `90187df5dc096eb45289ec3114d8e2c3494c1883a3c452eff0fbea481f0ccd2a`。Day 3 固件和三份主 Flash 备份校验通过。
- **主机模拟**　仓库外 `work/day4-check.yjarm82U/` 下的临时 C 测试引入同一份 `main.c`，替换驱动和时钟接口。检查配置不符、总线错误、单路就绪时跳过读取、双路就绪、读取失败、时间戳顺序、通道错误和负小数格式，断言均通过。未模拟真实串口耗时或传感器运动。
- **实板烧录与启动**　用户通过 1000 kHz 复位下连接烧录，工具报告擦除第 0–3 页、写入校验通过并复位。17:27:32 EST，串口 115200 8N1 输出 `CTRL1_XL=0x38` 和 `CTRL2_G=0x34`。外层 `work/day4-smoke.Jx2ePZG0/` 的启动短测只录了约 5 秒。首帧加速度三轴均为 39.199219 m/s²，保留原始记录，未用于三个正式窗口。
- **运动验收**　外层 `work/day4-motion.yRSvGjXg/` 保存三个独立串口会话和主机时间。用户确认首次静置时板子倾斜，之后翻面放稳，再绕板面法向往返旋转。[原始数据、分析方法与结果](../results/day4/README.md) 已放在仓库内。每组取板端 10 秒、552 条记录，窗口内序号连续，读错计数保持为零。静置和翻面后的 Z 轴均值为 +8.688 和 −9.706 m/s²，旋转时 Z 轴角速度范围 −1.417 至 +1.328 rad/s。
- **限制与复核**　重新打开串口时有旧行及损坏的起始行，已按文件记录排除范围，未改动原始字节。三个窗口的平均间隔约 18.10 ms，配置值对应 19.23 ms。未独立测量传感器时钟，也未读取 `INTERNAL_FREQ_FINE`，不能断言偏差来自某一个环节。后续 A/B 对照前须复核。当前固件仍连续输出文本，监听已关闭。
- **最终同步**　`aac2737` 重新构建的固件与实测 BIN 一致。[PR #4](https://github.com/XiaO0o/stm32-sensorbench/pull/4) 已合并，[Issue #3](https://github.com/XiaO0o/stm32-sensorbench/issues/3) 已关闭。用户快进同步后，Mac 与 GitHub 的 `main` 均为 [4850abc](https://github.com/XiaO0o/stm32-sensorbench/commit/4850abc5b758eb7ccf9c523e0f5e98c5f3758725)，四份 UART 文件校验及三组窗口复算均通过。

## 2026-12-19 · Day 3 续 · Mac 扩展坞复测、Hello World 与 IMU 身份验证

**验收结果**　Day 3 硬件验收通过。Mac 经扩展坞连接 CN8，板上为 IMU 诊断程序。两次启动均读到正确身份码。1000 kHz 下复位连接的前三页读回通过，热连接异常原因未定。

- **仓库**　复测开始时 `feat/zephyr-bringup` 与本地上游跟踪引用均为 `f6c26a7`，工作区干净。12/18 已验证该提交推送到 GitHub。首次推送被拒后，用户执行 `git fetch origin`，确认 Windows 记录 `42e5175` 和 Mac 验收记录 `a7d6750` 均基于 `f6c26a7`。Windows 实测数据来自 12/18 的提交。用户执行合并后，已在工作区整合两份文档的四处冲突。换机时先检查远程分支，避免用过期的本地跟踪引用判断同步状态。
- **连接与测试**　13:35–13:37（渥太华时间）USB 树显示 STLINK-V3 位于 USB 2.1 Hub 下，实际串口 `/dev/cu.usbmodem11303`。芯片 ID、容量及此前失败的 `0x08004000` 起始区间均可读。以 3300 kHz 读取一次、8000 kHz 读取两次，每份 2,097,152 字节，逐字节和 SHA-256 均一致。可与历史首块和本次第二块的独立读回对应。传输后再次连接并读取容量成功。不能单独归因于扩展坞或线材。见[复现命令与证据](bring-up.md)。
- **本机私有备份**　工作区外层目录下的 `work/hub-check-20261219.29QY3hIu/` 在 Git 仓库外。保留 `full-3300-a.bin`、两份 8000 kHz 副本、局部读回及 `SHA256SUMS`。已用 `shasum -a 256 -c SHA256SUMS` 校验。只覆盖内部主 Flash，不含外部存储、OTP 和选项字节，未测试恢复。禁止提交备份。
- **Hello World 烧录**　复核唯一的 B-U585I-IOT02A、芯片 ID `0x482`、启动地址 `0x08000000` 和三份备份。官方示例的 17,020 字节 BIN 与 HEX 和 Day 2 校验值一致。用户亲自在 zsh 执行[烧录命令](bring-up.md#hello-world-on-hardware)。三个目标扇区均有变化，工具从增量模式回退到常规写入，擦除第 0–2 页，替换原程序，报告 `Download verified successfully` 并软件复位。
- **实板输出**　13:43:01 EST 在上述串口以 115200 8N1 收到 Zephyr v4.5.0 启动行和 `Hello World! b_u585i_iot02a/stm32u585xx`。已关闭监听。原始记录在外层 `work/hello-uart-20261219.Ib4xnhR3/capture.log`。
- **烧录后只读复查**　外层 `work/hello-verify-20261219.S0f8eu9I/` 下的 `readback.bin`（8000 kHz）与 `pages-3300.bin`（3300 kHz）容量报告异常且内容不匹配，禁止用于恢复。降到 1000 kHz 后容量寄存器读到 `0x0800`。`full-1000.bin` 和 `full-1000-repeat.bin` 完全相同，开头与固件逐字节一致，第 2 页剩余部分为 `0xFF`，从 `0x08006000` 起与烧录前备份一致。高速读回异常的根因未确定。
- **GitHub 同步**　用户完成合并和推送，已通过 `git ls-remote` 确认 `feat/zephyr-bringup` 与本地同为 `f275a70`，包含 Mac 和 Windows 的先前记录。以下 IMU 实测记录在该提交之后产生。
- **IMU 实测**　核对 `work/day3-imu-id` 的板型、设备树、BIN、HEX 和 SHA-256，用户按[验收记录](bring-up.md#imu-hardware-result)执行烧录。1000 kHz 复位下连接（Under Reset）写入 19,776 字节并校验成功。14:17:14 EST 在 `/dev/cu.usbmodem11303` 以 115200 8N1 收到 I2C2 地址 `0x6B`、寄存器 `0x0F`、实测值 `0x6B` 和 PASS。监听已关闭。外层 `work/imu-uart-20261219.XvbU4J9f/capture.log` 保留带时间戳的串口记录。未测试六轴数据、采样率或中断。
- **IMU 启动后 SWD 复查**　1000 kHz 热连接报告 899 KiB，前三页读回与固件不匹配。外层 `work/imu-verify-20261219.1MupBeSr/pages.bin` 仅用于排查，禁止恢复。实际 200、1000、3300 kHz 下容量寄存器均读到 `0xF383`，与烧录前的 `0x0800` 不同。此前两次 1000 kHz 读回通过仅适用于当时的 Hello World 测试。
- **复位下连接对照**　用户按[对照命令](bring-up.md#imu-readback-comparison)以 1000 kHz 读取前三页并复位，未重刷。容量报告为 2 MiB。同目录 `pages-ur.bin` 共 24,576 字节，前 19,776 字节与诊断 BIN 逐字节相同，余下 4,800 字节均为 `0xFF`。本次没有读回其余页。14:21:06 EST 再次启动，四行串口输出与首次相同，两次身份读取均通过。第二份日志位于外层 `work/imu-retest-20261219.XjWhLL3W/capture.log`，监听已关闭。
- **最终同步**　验收记录提交 `358a304` 已推送。[PR #2](https://github.com/XiaO0o/stm32-sensorbench/pull/2) 已合并，[Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1) 已关闭。用户执行 `git pull --ff-only origin main` 后，Mac 与 GitHub 的 `main` 均为 [63385a5](https://github.com/XiaO0o/stm32-sensorbench/commit/63385a54d853a2eec61a7d797494c5064c2de80c)，合并结果与审查版本的文件树一致。审查时两份固件重新构建后均与实测 BIN 一致，四项模拟测试通过，GitHub 未报告 CI 检查。

## 2026-12-18 · Day 3 · Windows 工具链和两份镜像验证通过

**Windows 构建完成时（12/18 历史状态）**　沿用 `feat/zephyr-bringup` 和 [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)。Windows 已具备两个固件的独立构建环境。继续禁止擦除、烧录和写选项字节。原程序与私有归档保持不变，独立介质副本待做。实板启动、串口输出和 IMU 身份仍未验证。

- **GitHub 与 Git**　用户在内置 PowerShell 安装 GitHub CLI 2.108.0 并完成浏览器授权。用 `gh auth status`、`gh api user` 和 `gh repo view` 确认账号、HTTPS 和私有仓库权限。用户用 `git config --local` 设置作者名和 GitHub 隐私邮箱，实际作者与提交者均匹配 Mac 的历史身份。本次文档提交前，本地 HEAD、上游和 GitHub 功能分支均为 `f6c26a7`，Issue #1 开放，功能分支无开放 PR。
- **Windows 环境**　沿用 Git 和 7-Zip。用户通过 WinGet 安装主机工具，创建 `C:\sb\zephyrproject\.venv`，安装 west 1.5.0，在仓库外初始化 Zephyr v4.5.0，仅更新 `cmsis_6` 和 `hal_stm32`。核对三份源码的提交与 Mac 一致，清单验证通过。Python 3.12.10 满足全部 20 项 Windows 基础依赖，`pip check` 通过。SDK 1.0.1 位于 `C:\sb\zephyr-sdk-1.0.1`，实测 ARM GCC 14.3.0。当前终端的 PATH 调整在关闭后失效。新开终端按[英文记录](bring-up.md#windows-build-verification-on-2026-12-18)的已有工作区步骤恢复，无需重装。
- **构建验收**　两次 `west build` 分别使用 `C:\sb\build\day3-hello` 和 `C:\sb\build\day3-imu-id`，退出码均为 0。BIN 的 SHA-256 分别与 Mac 记录一致，ELF、复位向量和 HEX 校验通过。首次文本检查漏掉同一总线上的后续节点，改用 Zephyr 的设备树解析器并正确解析 GPIO 引用后，两份配置的 USART1、I2C2、地址和 PE11 均通过检查。两个默认烧录配置仍含 `--erase`，未执行。
- **下次开始**　在 `D:\CodeX\stm32-sensorbench` 先运行 `git status -sb`。核对当前分支、本地 HEAD 和 GitHub 功能分支的最新提交，保留任何未提交改动。独立介质就绪后再复制、验证私有归档。用户解除禁令前保持烧录暂停，不进入 Day 4。

## 2026-12-18 · Day 3 · Windows 只读对照通过

**只读对照完成时**　继续 [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1) 和 `feat/zephyr-bringup`。在 Windows 上用原线直连 CN8，两档 SWD 频率下共四次读回完整 2 MiB 内部 Flash，逐字节一致。保留原程序，暂停在烧录前。未擦除、未烧录、未写选项字节，未验证恢复、串口启动输出或 IMU 身份。今天不进入六轴采集。

- **本地与 GitHub**　用户在 Windows 内置 PowerShell 通过 Git Credential Manager 克隆已有私有仓库到 `D:\CodeX\stm32-sensorbench`。编辑记录前，`git status -sb` 显示工作树和暂存区干净，`git rev-list --left-right --count 'HEAD...@{upstream}'` 返回 `0 0`。用 `git ls-remote` 核对 GitHub 功能分支、本地 HEAD 和上游均为 [f6c26a7](https://github.com/XiaO0o/stm32-sensorbench/commit/f6c26a70fcf5b17253378efc0cf1e1e22e8820d4)，已包含 [IMU 诊断源码](../firmware/imu_id/src/main.c)。默认分支仍为 `main`。连接器返回 404，本机 Git 可读。未新建 Issue、分支或 PR。
- **环境**　Windows 11 x64 build 26300，后台 PowerShell 7.6.9，Git 2.53.0.windows.1，Git Credential Manager 2.7.0。未找到 GitHub CLI、west 或 Zephyr SDK，Git 提交身份尚未配置。本次对照无需重新构建。用户下载并安装 STM32CubeProgrammer 2.24.0 Win64 到默认路径，ZIP 的 CRC、安装器与 CLI 的签名、CLI 版本均核验通过。
- **USB**　渥太华时间 15:21，WinUSB 在 60 秒内重新打开调试接口 61 次，固件、模式和电压查询全部成功。15:31 板卡离线，用户确认期间未接板，不计入通信故障。22:16 重新接入同一端口，COM3、调试和存储接口均恢复。详见[英文实测记录](bring-up.md#windows-readback-on-2026-12-18)。
- **SWD 与备份**　`-l st-link` 确认板型和固件，Hot Plug 读到 `0x482`、Rev W、`0x0800` KiB。3300 kHz 下先复核首个 8 KiB 页和前两块 16 KiB，覆盖 Mac 失败的 `0x08004000`。随后以 3300 和 8000 kHz 各做两次完整读回，每份 2,097,152 字节。四份 SHA-256 相同，六份局部读回均匹配对应区间。每次完整读回后重新识别探针和容量成功。数据与 `SHA256SUMS.txt` 在本次 Windows 会话仓库外的 `work/preflash-win-20261218-2217/`，保留私有，不提交。仅覆盖内部主 Flash。
- **实板修订号**　用户核对板上贴纸为 `MB1551-U585AI-D01`。按 [UM2839 的标识规则](bring-up.md#board-revision-and-archive-on-2026-12-18)，PCB 修订号为 D，装配修订号为 01。SWD 报告的 W 仅指 MCU 芯片修订号。
- **保留方案**　保留 C 盘原件，在仓库外的 `D:\CodeX\SensorBench-Backups\B-U585I-IOT02A\2026-12-18-preflash` 建立私有归档。10 份二进制文件和原校验清单均与源文件逐字节相同，`Get-FileHash` 复核 10/10 通过。归档内 `README.md` 记录主镜像、覆盖范围和离线验证方法。未核对 ST 出厂镜像，未测试恢复，未备份外部 Flash、EEPROM 或选项字节。C、D 是同一硬盘的不同分区，独立介质副本按用户安排稍后再做。
- **下一步**　在 Windows 仓库根目录先执行 `git status -sb`。独立介质就绪后复制整个私有归档并重新核对校验清单。若继续对照 Mac，记录主机端口、线材和 Hub，每次尽量只改变一项。当前无法确定 Mac 失败的根因。保持禁止擦除和烧录，尤其不要运行会请求全片擦除的默认 Zephyr 烧录流程。

## 2026-12-18 · Day 3 · 烧录前检查（切换到 Windows 前的记录）

**切换前交接点**　Day 3 进行中，暂转 Windows 做只读对照。沿用 [私有仓库的 `feat/zephyr-bringup` 分支](https://github.com/XiaO0o/stm32-sensorbench/tree/feat/zephyr-bringup) 和 [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)。Mac 上两个固件均已编译，IMU 的四项模拟测试通过。只校验了内部 Flash 的前 16 KiB，未完成备份，未烧录，未收到实板 Hello World 输出，未实际读取 IMU 身份。先确认通信稳定和原程序保留方案。今天不进入六轴采集。

### Windows 新会话从这里开始

1. 先确认当前 Codex 操作的是连接开发板的 Windows 本机。使用本机 PowerShell，检查 Git、当前目录、已有仓库和 GitHub 账号权限。遵守 [AGENTS.md](../AGENTS.md)，用中文讲解，每次只给一条命令，用户执行 Git/GitHub 写操作、登录、安装和烧录。不要把 Mac 的路径或虚拟环境带到 Windows。
2. 交接准备时已核对 GitHub，功能分支仍为 Day 2 的 `aaf59f0`，`main` 为 `6428b4b`。先确认 Mac 的 Day 3 提交已推送。Windows 没有本地副本时克隆现有功能分支，已有副本时检查本地修改及分叉，在可快进时更新。核对本地 HEAD 与 GitHub 分支完整 SHA 相同，并确认有 `firmware/imu_id/src/main.c`。不要重新初始化、重复开 Issue 或覆盖本地工作。两台机器轮流工作，切换前推送并核验，切回后先同步。
3. 将克隆得到的 `stm32-sensorbench` 根目录设为 Codex 本地项目。先读本页和[技术记录](bring-up.md)。首次在仓库内执行 `git status -sb`。SDK、west 工作区、工具、构建产物和私有 Flash 读回文件留在原机器，按需要在 Windows 单独配置。
4. **Windows 首轮硬件检查可以独立进行**。同一块 B-U585I-IOT02A 尽量用原数据线连接 CN8。检查设备管理器、实际 COM 号与驱动状态，再用 STM32CubeProgrammer 检查 ST-LINK 板型、SWD 芯片 ID、容量和重复读回一致性。只出现串口不能证明 Flash 读写正常。Windows 状态尚待核实。
5. 用户预计 12/19 收到 USB-A 转 Micro-B 线，再测试 Mac 经扩展坞连接。记录主机、端口、线材及集线器变化。换线和换连接路径同时发生时，不能只归因于某一个因素。不要求额外采购。

### Mac 侧已验证与未完成项

- **本地与 GitHub**　恢复时本地 HEAD 和上游跟踪分支均为 `aaf59f0`，保留 Day 2 收尾日志。未新建分支、推送或修改 Issue。应用更新后内置终端为工作区外层目录的 zsh，仅显示 Conda `(base)`。从这里进入 Zephyr 的相对路径为 `work/zephyrproject/zephyr`，虚拟环境仍在其上一级。
- **镜像与配置**　核对 `build/CMakeCache.txt`、`build/zephyr/.config` 和 `zephyr.dts`。目标为 `b_u585i_iot02a/stm32u585xx`，示例为 `samples/hello_world`。HEX 从 `0x08000000` 起，解码后与 17,020 字节 BIN 一致，BIN 的 SHA-256 与 Day 2 相符。对照手册核实 USART1、I2C2、IMU 地址和中断引脚，详见[验收记录](bring-up.md)。尚未读取 `WHO_AM_I`。
- **实板**　14:22 重新枚举到一个 STLINK-V3 虚拟串口（`0483:374e`，`/dev/cu.usbmodem1103`）。`DIS_U585AI` 卷的 `DETAILS.TXT` 显示探针固件版本 `V3J8M3`。尚未核对实板修订号或通过 SWD 读取目标芯片，未烧录，未验证串口输出。
- **安装包已核验**　用户从 [ST 官网](https://www.st.com/en/development-tools/stm32cubeprog.html) 下载 `SetupSTM32CubeProgrammer_2.24.0_Mac-aarch64.zip`。归档 CRC 全部通过，保留 macOS 隔离属性解压到仓库外的 `work/stm32cubeprog-2.24.0`。安装器版本为 2.24.0，内置 Java 为 arm64。沙盒内签名服务报错，改由本机 `codesign` 严格验证通过，签名方为 STMicroelectronics SA。Gatekeeper 返回 `accepted` 和 `Notarized Developer ID`。
- **安装通过**　用户在内置终端打开已核验的安装器并完成向导。Zephyr 能从默认目录找到 `STM32_Programmer_CLI`，实测版本 2.24.0，包含 arm64。无需修改 PATH。沙盒内 CLI 未检测到探针，改用本机授权只读检查。
- **SWD 首次识别通过**　14:31 用 `-l st-link` 识别一块 B-U585I-IOT02A。通过 `-c port=SWD mode=HOTPLUG -ob displ` 读取 MCU 信息与选项字节，探针报告 3.30 V、8000 kHz。设备 ID 为 `0x482`（STM32U575/U585 系列），芯片修订版 W，PCB 修订号尚未确认。RDP Level 0，TZEN 和 SWAP_BANK 均为 0。读取容量寄存器 `0x0BFA07A0` 得到 `0x0800`，即 2048 KiB。
- **首次备份失败**　14:32 在仓库外的私有目录尝试 `-c port=SWD mode=HOTPLUG -u 0x08000000 0x200000 internal-flash.bin`。进度到 100% 后出现 USB 传输错误，退出码 1，未生成备份。请求 `freq=3300` 重试时报 `DEV_USB_COMM_ERR`，未确认实际降频。复查时 macOS 仍有串口，但 CLI 列出的固件版本与板型均为 `-`，即使退出码为 0 也不能判通过。未发现常用调试器进程。原因待查，未擦除、未烧录、未写选项字节。
- **重连后 USB 枚举不完整**　14:38–14:39 复查 `ioreg -p IOUSB -w 0`，仍能看到 STLINK-V3，USB 树中控制器和探针之间未见 Hub。没有虚拟串口或挂载的 `DIS_U585AI`。CLI 返回 `DEV_CONNECT_ERR`，板型与版本均缺失。内核日志显示配置描述符请求 9 字节，返回 0 字节（`0xe00002ed`）。此次未进入 SWD 阶段，未继续读取 Flash，未烧录。
- **第二个 USB-C 口直连**　用户确认没有扩展坞。14:41–14:44 复查 USB 路径变化，串口为 `/dev/cu.usbmodem2103`，探针重新报告正确板型与版本。SWD 实测 3300 kHz，容量寄存器仍为 `0x0800`。首个 8 KiB 页可读，连续读 2 MiB 再次失败。重新识别后按 16 KiB 分块，首块两次一致且前半与单页读回相符。下一块在 `0x08004000` 读取失败，探针又报 `DEV_USB_COMM_ERR`。仅核实 16 KiB，未完整备份。Hello World HEX 覆盖前三个 8 KiB 页。
- **备份工具**　仓库外 `work/preflash-20261218.rfGGwdCf/` 存放本机私有备份和只读脚本 `read_flash.py`，禁止提交。模拟内容不一致、短读和传输异常均能停止并从已验证块继续。实板尚未完成全程验证。
- **第三个 USB-C 口直连**　用户确认第三个口已接好。14:47 USB 路径 `01100000`，虚拟串口 `/dev/cu.usbmodem1103`，ST-LINK 板型与版本正确。3300 kHz 热连接返回设备 ID `0x482` 和 Rev W，随后报 `Fail to read NVM Size` 和 USB 管道停滞，退出码 1。本轮未读到容量寄存器，也未继续读备份块。三个直连口均出现过错误，尚不能区分线材、探针或主机兼容性问题。用户没有扩展坞，不要求购买。
- **IMU 身份程序已构建**　新增 [firmware/imu_id](../firmware/imu_id/src/main.c)。在 Zephyr 源码根目录激活虚拟环境后执行 `west build -b b_u585i_iot02a -d ../../day3-imu-id ../../../outputs/stm32-sensorbench/firmware/imu_id`。目标为 STM32U585，链接占用 Flash 19,776 B、RAM 4,360 B。原 Hello World 校验值未变。首次镜像检查误设 HEX 必须连续，复核 ELF 布局和 `objcopy --gap-fill 0xFF` 后确认两段 HEX 与 BIN 对应数据一致，间隔四字节填充正确。
- **模拟测试**　用临时主机测试程序替换 I2C 调用，直接编译诊断程序的 `main.c`。控制器未就绪、读取失败、错误 ID 和匹配 ID 四种模拟情况均按预期处理。未烧录，未收到实板串口输出，未实测 IMU 身份。详细步骤见[英文记录](bring-up.md)。
- **切换前检查**　暂停在 Mac 三个直连口之间的重复尝试。交接准备时 Mac 本地有 README、技术记录、开发日志和三个 IMU 诊断工程文件待提交。检查真实 Git 状态后继续，避免重复操作。根因仍未确定。

## 2026-12-18 · Day 2 收尾复核 · 已通过

**收尾记录**　12/16 完成构建、USB 枚举和本地提交，12/18 复核推送结果。原排期只表示计划。当时 Day 3 尚未开始，后续沿用 `feat/zephyr-bringup` 和 [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)。

- **本地**　用户在内置终端暂存了五份文档并提交。检查 `git status -sb` 和 `git rev-list --left-right --count 'HEAD...@{upstream}'`，补写本条前工作区干净，领先和落后均为 0。此条随下一次实质改动提交。
- **GitHub**　用户从 Zephyr 源码根目录执行 `git -C ../../../outputs/stm32-sensorbench push -u origin feat/zephyr-bringup`。用 GitHub CLI 只读查询远端，确认[功能分支](https://github.com/XiaO0o/stm32-sensorbench/tree/feat/zephyr-bringup)、本地 HEAD 和上游跟踪分支指向[同一提交](https://github.com/XiaO0o/stm32-sensorbench/commit/aaf59f02b7d94925f6bf4032d8666fb3dc3b6e07)。其父提交仍是远端 `main` 的 Day 1 基线。Issue 开放，前三项已有[验收证据](bring-up.md)，远端清单尚未勾选，该分支没有开放的 PR。
- **实板**　12/16 已确认 STLINK-V3 与虚拟串口枚举。尚未验证 SWD、烧录、复位后串口输出和 IMU 身份。本次复核未操作硬件。
- **下次开始**　在 SensorBench 仓库先运行 `git status -sb`，保留本条日志，再用 `command -v STM32_Programmer_CLI` 和 Zephyr 默认搜索路径复查烧录工具。重新枚举串口，核对板卡、构建目录及出厂程序保留需求。默认烧录配置会请求全片擦除。

## 2026-12-16 · Day 2 · 构建与 USB 枚举通过

**推送前记录**　已同步 Day 1 基线，SensorBench 当前分支为 `feat/zephyr-bringup`。两次 Hello World 构建和 CN8 接板后的 USB 枚举均已通过，未烧录。Day 2 收尾由用户在内置终端暂存、提交并推送文档。恢复会话时先在 SensorBench 仓库运行 `git status -sb`，核对本地与远端提交，跳过已完成的步骤。等用户明确说“继续 Day 3”再进入下一阶段。下方 Day 1 到货预估和排期仅用于回顾。

### 本地、远端和实板分别验收

| 范围 | 已核实 | 待完成 |
| --- | --- | --- |
| 本地 Git | 已执行 `git switch -c feat/zephyr-bringup main`。检查 `git status -sb` 和 `git rev-parse HEAD main origin/main`，切换时工作树干净，三者起点一致。 | 提交前核对暂存区仅含 AGENTS、README、实验计划、构建记录和本日志。 |
| GitHub 基线 | 本机 CLI 确认账号与仓库所有者一致。用户创建[私有仓库](https://github.com/XiaO0o/stm32-sensorbench)，关联 `origin` 并执行 `git push -u origin main`。GitHub API 确认默认分支 `main` 指向 [Day 1 原提交](https://github.com/XiaO0o/stm32-sensorbench/commit/6428b4b52a04cd0975158c9e254b41962df3cf2d)，本地跟踪 `origin/main`。 | 本记录写于功能分支首次推送前。推送后比对本地与 GitHub 上功能分支的 SHA。 |
| GitHub 任务 | 查重后由用户创建 [Issue #1](https://github.com/XiaO0o/stm32-sensorbench/issues/1)。创建时五项均未勾选。已取得前三项的本地证据，未修改远端清单。 | Day 2–3 共用此 Issue 和分支。完成全部条件前用 `Refs #1`，暂不开 PR。 |
| 无板构建 | 两次干净构建均成功，BIN 和 HEX 分别逐字节相同。见[构建记录](bring-up.md)。 | 编译和链接通过，仍需验证板上运行结果。 |
| 硬件 | 用户确认 ST B-U585I-IOT02A 到货并接好。macOS 枚举出 STLINK-V3 和一个虚拟串口，二者的 USB 厂商和产品编号一致。 | 板卡修订号、SWD 通信、烧录、复位后串口输出和 IMU 身份尚待核实。 |

后续先读 [AGENTS.md](../AGENTS.md) 和本页，再核对实际分支及未提交改动。用户在 Codex 内置终端（zsh）亲自执行写入 Git 或 GitHub 的操作、登录、安装和烧录。每次仅提供一条可直接执行的命令，检查实际输出后再继续。先前连接器无法访问此私有仓库，已用本机 GitHub CLI 只读核验。遇到 404 先核对身份和权限，保留已有仓库。

### 工具链检查与下一步

- 用 `sw_vers`、`uname -m`、`command -v`、版本命令、Homebrew 安装清单及常用路径复查。macOS 26.7.3，arm64，zsh 5.9。Git 2.54.0、gh 2.103.3、Homebrew 7.0.21（`/opt/homebrew`）、Apple Clang 21.0.0、gperf 3.0.3 可用。
- 内置终端提示符显示 Conda `(base)`。安装前后台 `python3` 为 3.14.5，Conda 基础环境解释器为 3.14.6。两个终端的 PATH 可能不同，使用显式解释器路径。初查未找到 west、Zephyr SDK、Arm 交叉编译器或 STM32CubeProgrammer。
- **已验证**　用户在内置终端执行 `/opt/homebrew/bin/brew install python@3.12 cmake ninja dtc`。核对 Homebrew 清单并逐一运行 `/opt/homebrew/bin` 下的四个工具，得到 Python 3.12.16（arm64）、CMake 4.5.1、Ninja 1.13.2、DTC 1.8.1。Python 可导入 `venv`、`ensurepip` 和 `ssl`。
- Python、CMake 和 DTC 达到 [Zephyr v4.5.0 入门指南](https://raw.githubusercontent.com/zephyrproject-rtos/zephyr/v4.5.0/doc/develop/getting_started/index.rst) 所列版本下限。该版本源码的 [SDK_VERSION](https://raw.githubusercontent.com/zephyrproject-rtos/zephyr/v4.5.0/SDK_VERSION) 指定 1.0.1，与已安装版本一致。
- **虚拟环境已创建**　用户在仓库根目录执行 `/opt/homebrew/bin/python3.12 -m venv --prompt sensorbench-zephyr ../../work/zephyrproject/.venv`。已验证该目录在仓库外，Python 3.12.16（arm64）与 pip 26.2.2 均使用该环境，系统及用户包目录未混入。
- **已激活**　用户在仓库根目录的内置终端（zsh）运行 `source ../../work/zephyrproject/.venv/bin/activate`。提示符已出现 `sensorbench-zephyr`，仍显示 Conda `(base)`。独立检查确认专用解释器加载的是该环境内的 pip。激活只影响当前 shell，新开终端时重新核对。
- **west 已验证**　用户在仓库根目录运行 `../../work/zephyrproject/.venv/bin/python -m pip --require-virtualenv install west==1.5.0`。虚拟环境内的 `west --version` 返回 `West version: v1.5.0`，模块位于 `.venv/lib/python3.12/site-packages/west`，`pip check` 未发现依赖冲突。
- **工作区已验证**　用户在 SensorBench 仓库根目录运行 `../../work/zephyrproject/.venv/bin/west init --mr v4.5.0 -o=--depth=1 ../../work/zephyrproject`。Git 警告提到的 `d6e5dc6` 是附注标签对象。核对 `v4.5.0^{commit}` 和 `HEAD` 均为 [官方发布提交 41d10b5](https://github.com/zephyrproject-rtos/zephyr/commit/41d10b59730406bbab4ca9f1fbbe9e96aafb4966)。Zephyr 源码树干净，`west manifest --validate` 通过，清单为 `zephyr/west.yml`。目标板定义和 Hello World 示例存在。无需重新初始化。
- **已进入源码目录**　用户从 SensorBench 仓库根目录执行 `cd ../../work/zephyrproject/zephyr`。已从这里用 `west topdir` 核实上一级为包含 `.west` 和 `.venv` 的工作区。
- **模块已验证**　用户在 Zephyr 源码根目录运行 `../.venv/bin/west update --narrow -o=--depth=1 cmsis_6 hal_stm32`。逐项比较各模块的 `HEAD` 与 `west.yml`，`cmsis_6` 为 `1c1840af7a7e757d6e2fec3ddb0e5ce0dfcc93c8`，`hal_stm32` 为 `c9550199186236d610092f4005f8c9bae2a6bfcf`，均完全一致。两个工作树干净，已找到 `core_cm33.h` 和 `stm32u585aiixq-pinctrl.dtsi`。
- **Python 基础依赖已验证**　用户在 Zephyr 源码根目录执行 `../.venv/bin/python -m pip --require-virtualenv install -r scripts/requirements-base.txt`。筛选系统条件后 19 项全部满足要求，`pip check` 无冲突。SDK 命令可加载，`west boards` 可列出 `b_u585i_iot02a`，这只验证了目标板定义。
- **SDK 已验证**　用户在 Zephyr 源码根目录运行 `../.venv/bin/west sdk install --version 1.0.1 --install-base ../.. --gnu-toolchains arm-zephyr-eabi`。SDK 位于仓库外的 `work/zephyr-sdk-1.0.1`，已向 CMake 注册。确认实际编译器为 arm64 主机上的 GCC 14.3.0，目标为 `arm-zephyr-eabi`。安装器跳过了可选的 macOS 主机工具。未使用 ccache。
- **无板构建通过**　在 Zephyr 源码根目录激活虚拟环境后运行 `west build -p always -b b_u585i_iot02a -d build samples/hello_world`，另用独立空目录复建。两次退出码均为 0。用 `cmp` 核对两份 BIN 和两份 HEX。链接器报告示例静态占用 Flash 17,020 B、RAM 4,192 B。ELF、镜像摘要和复现步骤见[英文记录](bring-up.md)。生成的设备树选择 USART1、115200 波特，传感器节点尚未在实板上验证。
- **USB 初始观察**　16:09（渥太华时间）检查 `ioreg -p IOUSB -w 0` 未见 ST-LINK 名称，未见 `/dev/cu.usbmodem*` 或 `/dev/tty.usbmodem*` 节点。此时未确认是否已插线，不能据此判断板卡好坏。
- **接板枚举通过**　18:30 复查仍未见设备。用户确认接好 CN8 后，18:42–18:43 通过 `ioreg -p IOUSB -w 0` 观察到新增的 STLINK-V3。USB 注册表和 pySerial 3.5 均报告 STMicroelectronics，VID/PID 为 `0483:374e`。在 Zephyr 源码根目录运行 `../.venv/bin/python -m serial.tools.list_ports '0483:374e'`，仅匹配 `/dev/cu.usbmodem1103`。注册表确认 `/dev/tty.usbmodem1103` 是同一串口的另一个入口。重连时重新枚举，程序中不写死端口号。未打开串口或读写目标芯片。
- **烧录前检查**　后台 PATH 和 Zephyr 在 macOS 默认检查的路径中均未找到 `STM32_Programmer_CLI`。已核对 `build/zephyr/runners.yaml` 和该版本烧录脚本，默认配置请求全片擦除。Day 3 先复查工具路径并补齐缺失项，确认目标板、构建目录和是否需要保留出厂固件，说明覆盖风险后由用户亲自执行。届时再验证复位后 115200 8N1 串口输出。今天未开发 IMU 采集或 Python 上位机。

### 调整后的计划（渥太华时间）

以下均为目标。每天最多 8 小时，12 个核心日共最多 96 小时，最多 3 个弹性日，总计不超过 120 小时。

| 日期 | 开发日 | 目标 |
| --- | --- | --- |
| 12/15 | Day 1 | 本地基线，已完成。 |
| 12/16 | Day 2 | 首次同步、Issue 和分支约 1.5 小时，工具链约 3 小时，示例构建与板卡枚举约 2 小时，证据、文档及分支提交和推送约 1.5 小时。 |
| 12/17 | Day 3 | 真板 Hello World、115200 8N1 串口、ISM330DHCX 标识、总线和设备树。复用提前完成的验收证据。 |
| 12/18 | Day 4 | 52 Hz 六轴采集，静置、翻面、绕轴旋转各 10 秒，检查单位、方向与时间戳。 |
| 12/19 | Day 5 | 定义帧格式、字节序、CRC、序号和复位规则，准备正常、截断、粘包和坏帧样本。 |
| 12/20 | Day 6 | Python 串口解析、重新同步、原始日志、CSV、pytest 和首张图。 |
| 12/21 | Day 7 | A 版同步发送，保留可复现提交和真板日志。 |
| 12/22 | Day 8 | B 版分线程和有界队列，满时丢新帧并计数。保持时间戳位置一致，入队前生成序号。 |
| 12/23 | Day 9 | 验证 START、STOP、STATUS、非法指令与断线恢复，分列模拟、回放和实板结果。 |
| 12/24 | Day 10 | 按[实验计划](experiment-plan.md)完成 52 Hz A/B 正常与延迟工况的 12 轮实测，目标 v0.1、图表与简历初稿。 |
| 12/25 | 休息 | 不安排开发。 |
| 12/26 | Day 11 | 26 和 104 Hz 各测 10 分钟，固定配置测 30 分钟稳定性。 |
| 12/27 | Day 12 | 复现检查、英文 README 和报告、60 秒演示与候选版本。 |
| 12/28–30 | 弹性日 | 优先修复和补测。余量用于有证据的性能优化、自动化构建、日志回放、图表、英文演示和面试复盘。 |
| 12/31–2027/01/03 | 日历缓冲 | 不增加开发工时，01/03 备好简历，按项目计划 01/04 为首次上传截止日。 |

**复用边界**　分开数据输入、解析和分析，记录设备来源、时间基准、单位、采样频率与坐标轴约定。有余量时用真实 IMU 日志离线回放，比较不同动作的角速度波动。当前项目不涉及机器人控制、舵机、步态、强化学习、ROS 2 或额外采购，不宣称已兼容 MicroDuck。

---

## 2026-12-15 · Day 1 · 项目启动

**Day 1 结束时**　仓库初始化与实验设计。开发板按未到货处理。Day 2 尚未开始，等用户明确说“继续 Day 2”。新会话先读 [AGENTS.md](../AGENTS.md) 和本页，再检查 Git 状态。

### 今天做了什么

- 完整阅读启动指令与四页项目规划。当前工作区只含空的输出和临时目录，未处于其他 Git 仓库内。在独立的 `outputs/stm32-sensorbench` 初始化本地 `main` 分支，已有 Git 身份可用。未绑定远程仓库（remote），未推送。
- 在 [README](../README.md) 写明项目状态、数据路径与首版范围。在[实验计划](experiment-plan.md) 固定对照条件和验收方式。在 AGENTS.md 约定教学、测试、记录和提交规则。用 [.gitignore](../.gitignore) 分开构建产物、私人资料与可复核的实验记录。
- 首版只做 52 Hz。A 同步发送，B 使用有界消息队列（bounded message queue），队满丢新帧并计数。每版分正常与每发送 100 帧暂停 40 ms 两种工况，每种 3 轮，预热 5 秒后计量 60 秒。计划 12 份真板日志，本日采集 0 份。
- 目标周期（nominal period）为 `1000 / 52 ≈ 19.23 ms`。用板端单调时间戳衡量采集节奏，跳过跨重启或缺帧的间隔。串口缓冲会改变主机收到数据的时刻。序号缺口只能说明有记录缺失，定位时要核对读失败、队列丢弃和 CRC 计数。

### 环境只读检查

检查范围为当前 Codex 会话可见的 macOS 终端（zsh）。使用 `sw_vers`、`uname -m`、`command -v`、版本命令和 Python 包元数据，另查常用安装目录、SDK 环境变量及 CMake 注册目录。未找到仅表示检查范围内未发现，其他机器或自定义目录仍需复核。

| 项目 | 本次观察 | 对后续工作的影响 |
| --- | --- | --- |
| 主机与基础工具 | 已验证 macOS 26.7.3、arm64、Homebrew 7.0.21、Apple Clang 21.0.0、gperf 3.0.3 | 命令行工具可见。主机编译器与 STM32 交叉编译器用途不同。 |
| Git 与 GitHub CLI | 已验证 Git 2.54.0、gh 2.103.3，已配置提交身份 | GitHub 登录状态、远程权限和同步均未验证。 |
| Python | 已验证默认 Python 3.14.5、pip 26.1.1、venv 模块。未找到可直接调用的 `python3.12` | 3.14 满足版本下限，依赖兼容性尚未实测。Codex 内置的文档处理环境不计入项目工具链。 |
| CMake、Ninja、DTC | 未找到 `cmake`、`ninja`、`dtc` | 无板构建前补齐。DTC 是设备树编译器（devicetree compiler）。 |
| west、Zephyr SDK | 未找到 `west`、SDK 或 `arm-zephyr-eabi-gcc`，未设置 `ZEPHYR_BASE` 和 `ZEPHYR_SDK_INSTALL_DIR` | 当前环境无法判断项目能否交叉编译，须用示例验收。 |
| STM32CubeProgrammer | 未找到应用或 `STM32_Programmer_CLI` | 默认烧录工具。可在编译验收后准备，实板连接与串口号未知。 |
| Python 主机端依赖 | 当前默认解释器未找到 pyserial、pytest、NumPy、Matplotlib | 后续在单独的主机虚拟环境中安装并验证。 |

### 兼容性依据与待核实事项

- Day 2 候选为 [Zephyr v4.5.0 稳定版](https://docs.zephyrproject.org/latest/releases/index.html)。该标签的[入门指南](https://raw.githubusercontent.com/zephyrproject-rtos/zephyr/v4.5.0/doc/develop/getting_started/index.rst) 要求 Python ≥ 3.12、CMake ≥ 3.28.0、DTC ≥ 1.4.6，推荐 Python 3.12，列出 Ninja 但未给出最低版本。[基础依赖](https://raw.githubusercontent.com/zephyrproject-rtos/zephyr/v4.5.0/scripts/requirements-base.txt) 声明 west ≥ 0.14.0。按实际解析版本记录，暂未锁定。
- [该标签的 SDK_VERSION](https://raw.githubusercontent.com/zephyrproject-rtos/zephyr/v4.5.0/SDK_VERSION) 指向 [SDK 1.0.1](https://github.com/zephyrproject-rtos/sdk-ng/releases/tag/v1.0.1)。主机包选 macOS AArch64，目标工具链选 GNU `arm-zephyr-eabi`。[STM32CubeProgrammer 2.24.0 的系统要求](https://dev.st.com/stm32cube-docs/prog/2.24.0/en/docs/markup/CubeProg_How_To_Start/CubeProg_System_Requirements.html) 列出 macOS 26 与原生 ARM64 支持。以上均为资料核查。
- [Zephyr 板卡页](https://docs.zephyrproject.org/latest/boards/st/b_u585i_iot02a/doc/index.html) 给出构建目标、UART1 和默认烧录工具，传感器概览却写了 SPI。[v4.5.0 板级设备树](https://raw.githubusercontent.com/zephyrproject-rtos/zephyr/v4.5.0/boards/st/b_u585i_iot02a/b_u585i_iot02a-common.dtsi) 和实验计划所引 ST UM2839 均指向 I²C2、7 位地址 `0x6B`、INT1 接 PE11。构建时查生成的设备树，到货后再读 `WHO_AM_I`。地址和标识值碰巧相同。

### Day 1 验收与复查

- `git check-ignore --no-index` 检查 44 个示例路径，24 个应忽略、20 个应允许跟踪，均符合预期。检查不创建示例文件。
- 逐项检查了 9 处仓库内链接和 10 个不同的官方资料链接。核对实验表的 4 种工况、重复次数与计量时长，合计为 12 轮计划。此处只检查了文档。
- 在项目根目录用 `git status --short --branch` 检查工作树，用 `git log -1 --oneline` 查看实际提交号，用 `git show --stat -1` 复核本次五个文件。首个检查点以 Git 历史为准。
- 本日未安装软件，未创建项目虚拟环境，未写业务代码，未构建、烧录、执行协议用例或测试硬件。性能数据均未测。
- 后续同步 GitHub 前先确认所有者、可见性和目标仓库 `stm32-sensorbench`。仅在获得授权后绑定远程地址，检查远端历史，再推送本地分支。不得覆盖远端已有内容。

### Day 2 计划 · 2026-12-16 · 尚未执行

目标是让 Mac 上的交叉编译工具链（cross-compilation toolchain）为目标板生成可执行文件，验证从版本选择到链接的完整流程。

1. 在这台 Mac 的 Terminal（zsh）中进入 `stm32-sensorbench` 仓库根目录。读完交接记录后第一条命令为 `git status --short --branch`，预期只有 `## main`。如有改动，先确认归属并保留。
2. 复核同一终端的架构、PATH 和依赖。保留系统默认 Python，优先单独使用 3.12。补齐 CMake、Ninja、DTC 等工具，核对 gperf，按官方 macOS 清单检查其他辅助工具。
3. 在仓库外建独立 Zephyr 工作区和虚拟环境（virtual environment），安装 west，按指定标签获取 Zephyr 及模块，安装对应 Python 依赖和 SDK。记录 Zephyr 提交号、模块版本、SDK 和编译器版本。主机分析工具使用另一套虚拟环境。
4. 激活 Zephyr 环境，进入外部工作区的 `zephyr` 源码根目录，再执行下方计划命令。STM32CubeProgrammer 可独立准备，板卡未到前不烧录。

```sh
west build -p always -b b_u585i_iot02a samples/hello_world
test -s build/zephyr/zephyr.elf
```

**验收条件**　两条命令均返回 0，目标板正确，ELF 非空。核对 `build/zephyr/zephyr.dts` 的 I²C2、IMU 和 USART1，记录命令、实际版本、构建摘要与异常。该结果只能证明示例编译链接成功。真板启动、通信和传感器仍待验证。

### 后续里程碑（目标日期）

- 12/17–18 定义协议与测试样本，完成主机端离线测试。12/21 为预计到货日，实际到货时间待确认。
- 12/22–24 验收板卡、验证六轴数据并保留 A 版。12/26–28 实现 B 版、自动测试和对照实验，争取形成有实测证据的 v0.1。
- 12/29–30 视时间做扩展实验、复现检查、英文报告和 60 秒演示，目标 v1.0。若到货推迟，先保住 52 Hz A/B 与原始证据。
- 每开发日最多 8 小时，12 个核心日合计最多 96 小时。12/31、2027-01-02 和 01-03 为缓冲日，总计最多 120 小时。按项目计划在 01-03 前备好简历，01-04 为首次上传截止日。
