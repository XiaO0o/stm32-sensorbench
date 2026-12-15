# SensorBench 开发日志

## 2026-12-15 · Day 1 · 项目启动

**当前交接点**　仓库初始化与实验设计。开发板按未到货处理。Day 2 尚未开始，等用户明确说“继续 Day 2”。新会话先读 [AGENTS.md](../AGENTS.md) 和本页，再检查 Git 状态。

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
