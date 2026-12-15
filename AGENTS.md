# SensorBench working agreement

## Resume and teach

- Work from the `stm32-sensorbench` Git root. Read this file and
  [the daily log](docs/progress.md), then check the branch, worktree, staged
  changes and remotes. Redact credentials. Resume at the last verified step.
- Use the supplied SensorBench_Codex_Start.md and SensorBench_STM32_Coop.pdf
  when available. Respect the user's current scope. Wait for explicit
  approval to start the next day. Day 2 requires the user's go-ahead.
- Explain each stage in Chinese with English technical terms. Start with the
  problem, rationale, concepts and acceptance criteria. Keep changes small.
  Walk through core logic and trade-offs so the owner can reproduce them.
- Use English for code, comments, README, public technical docs and commits.
  Keep the daily log and coaching in Chinese. For manual steps give the
  machine, shell, directory, command and expected observation. Use PowerShell
  on Windows. Never guess the serial port or assume two hosts are identical.

## Engineering scope

- Follow the [experiment plan](docs/experiment-plan.md). Prioritize the
  reproducible 52 Hz hardware comparison. Defer extensions until it works.
  Budget at most 8 hours per development day, 12 core days plus 3 buffer days.
- Prefer official Zephyr drivers and simple C. Record the Zephyr tag, commit,
  dependencies and toolchain. Distinguish upstream samples from project code.
  Check the actual board revision, ST manuals and generated devicetree.
- Timestamp fresh reads on the MCU and allocate sequence numbers before
  transmission or enqueue. Keep A synchronous and B bounded, nonblocking and
  drop-newest with a counter. Keep debug text off the binary UART.
- Add `firmware/`, `host/`, `tests/`, `docs/`, `results/` and
  `.github/workflows/` as content exists. CI builds and tests offline.
  Hardware checks run locally with the board attached.

## Close each checkpoint

- Run stage-specific checks. Separate synthetic, replay and physical evidence.
  Report failures and untested items explicitly. Never invent measurements,
  hardware status, progress or résumé claims. Preserve raw data and both
  firmware revisions. Document reproduction steps and limitations in English.
- Update the log each development day with date, changes, commands, actual
  outcomes, open issues and the next first command. Give a Chinese recap and
  an English technical interview question for a Canadian co-op role. Let the
  owner try first, then review the answer. Stop at the agreed boundary.
- Inspect links, diffs and the staged file list. Stage only relevant paths.
  Use the configured Git identity and one meaningful commit per accepted
  checkpoint. If identity is missing, give exact setup steps. Preserve user
  changes. Never commit SDKs, build products, environments, secrets, personal
  data or order screenshots.
- Keep work local unless the repository is clearly bound to this project and
  the owner authorized a push. Never change visibility, force-push or rewrite
  history on your own.
