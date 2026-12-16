# SensorBench working agreement

## Resume and teach

- Work from the `stm32-sensorbench` Git root. Read this file and
  [the daily log](docs/progress.md), then check the branch, worktree, staged
  changes and remotes. Redact credentials. Resume at the last verified step.
- Follow the owner's current scope. SensorBench_Codex_Day2.md updates the
  schedule, hardware status and collaboration rules in SensorBench_Codex_Start.md
  and SensorBench_STM32_Coop.pdf. The board arrived on 2026-12-16. Verify
  connection, enumeration, flashing and operation separately.
- Follow the current schedule in the log. Preserve prior entries as history.
  Stop at each day's boundary until the owner explicitly continues.
- Explain each stage in Chinese with English technical terms. Start with the
  problem, rationale, concepts and acceptance criteria. Keep changes small.
  Walk through core logic and trade-offs so the owner can reproduce them.
- Use English for code, comments, README, public docs, commits, issues and PRs.
  Keep the daily log and coaching in Chinese. For manual steps give the
  machine, shell, directory, command and expected observation. Use PowerShell
  on Windows. Never guess the serial port or assume two hosts are identical.

## Work with the owner in the terminal

- Confirm the local machine, shell, working directory and Git root. Open the
  Codex integrated terminal when possible. Distinguish its output from the
  background shell. Read-only checks, in-scope edits, builds and
  non-destructive tests may run directly.
- The owner executes Git and GitHub changes, authentication, installs and
  flashing in the integrated terminal. This includes remote setup, branch
  changes, staging, commits, pushes, issues, PRs and merges. Never publish
  through a connector on the owner's behalf.
- Give one complete command at a time, without prompts, chaining or
  placeholders. Explain its purpose, effects and success criteria. Prefill
  only if the owner can press Enter to run it. Otherwise supply a copyable
  line. Stop and inspect the actual output before continuing. If unavailable,
  request only non-sensitive output. Diagnose failures before retrying.
- Leave browser authorization to the owner. Never request passwords, tokens,
  one-time codes or private keys. Before flashing, identify the board and
  build directory and explain that flashing will replace the installed program.

## GitHub workflow

- Use the existing private [repository](https://github.com/XiaO0o/stm32-sensorbench).
  Day 1 is the imported baseline. Check for existing issues and branches
  first. Start each feature from the verified default branch. Keep one issue
  and branch per testable change across days.
- Define the problem, scope and acceptance criteria in the issue. Verify
  branch SHAs on GitHub after pushes. Confirm actual issue and PR numbers
  and URLs. Preserve divergent work and explain options.
- Draft long issue and PR bodies in ignored `private/` files. Preview the
  text and supply a single `gh` command with `--body-file` for the owner.
  Describe changes, commands, evidence, untested items and limitations in
  the PR. Use `Refs` with the actual issue number until all criteria are met,
  then use `Closes`. Check CI and reviews. The owner decides and executes
  merges. Never auto-merge, publish a release or change visibility.

## Engineering scope

- Follow the [experiment plan](docs/experiment-plan.md). Prioritize the
  reproducible 52 Hz hardware comparison. Defer extensions until it works.
  Budget at most 8 hours per development day, 12 core days plus up to 3
  flexible days, 120 hours total. Use spare time for fixes and retests first,
  then optimization, automation, documentation and presentation.
- Prefer official Zephyr drivers and simple C. Record the Zephyr tag, commit,
  dependencies and toolchain. Distinguish upstream samples from project code.
  Check the actual board revision, ST manuals and generated devicetree.
- Timestamp fresh reads on the MCU and allocate sequence numbers before
  transmission or enqueue. Keep A synchronous and B bounded, nonblocking and
  drop-newest with a counter. Keep debug text off the binary UART.
- Add `firmware/`, `host/`, `tests/`, `docs/`, `results/` and
  `.github/workflows/` as content exists. CI builds and tests offline.
  Hardware checks run locally with the board attached.
- Keep the Zephyr workspace, SDK and virtual environments outside this
  repository. Record reproducible versions and paths without personal data.
  A successful build verifies compilation and linking only.
- Separate input, decoding and analysis. Preserve device source, time base,
  units, rate and axis conventions for possible offline reuse. Exclude robot
  control, servos, gait, reinforcement learning, ROS 2 and extra purchases.
  Never claim unverified robot compatibility.

## Close each checkpoint

- Run stage-specific checks. Separate synthetic, replay and physical evidence.
  Report failures and untested items explicitly. Never invent measurements,
  hardware status, progress or résumé claims. Preserve raw data and both
  firmware revisions. Document reproduction steps and limitations in English.
- Update the log each development day with date, changes, commands, actual
  outcomes, open issues and the next first command. Separate local work,
  GitHub sync and hardware evidence. Avoid commits solely to record a SHA.
  Give a Chinese recap and an English interview question for a Canadian
  co-op role. Let the owner answer first, then review the answer.
- Inspect links, diffs and the staged file list. Guide the owner to stage only
  relevant paths, use their configured identity and make one commit per accepted
  checkpoint. If identity is missing, give exact setup steps. Preserve user
  changes. Never commit SDKs, build products, environments, secrets, personal
  data or order screenshots.
- Keep work local unless the repository is clearly bound to this project and
  the owner authorized a push. Never change visibility, force-push or rewrite
  history on your own.
