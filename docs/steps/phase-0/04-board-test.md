# 04 — Board test loop and doctor

**Goal:** The owner runs one command on the board and the result reaches the next session through git.

**To do**
- `gemlift/onboard/doctor.py` (standard library only, Python 3.10): collect OS release, kernel, Python version, board model string from the device tree, RAM, free disk, presence and version of the Edge AI package, TIDL runtime libraries, accelerator firmware/remoteproc state, whether the current user can reach the accelerator. Each item: name, value, status ok|warn|fail|unknown, short reason. Never crash on a missing file.
- Runs both as `python3 -m gemlift.onboard.doctor` (no install) and behind `gemlift doctor`.
- `scripts/board-test.sh [--push]`: bash + board Python only. Runs doctor, later phases add their tests. Writes `results/<board-id>/<YYYY-MM-DD>-<commit>/summary.json` and `summary.txt` (at most 20 lines, last line `board-test: OK|FAIL`). With `--push`: commits only that folder and pushes; on push failure prints the manual command.
- Compare doctor output with `boards/t3-gem-o1/profile.yaml` reference_env; mismatch is `warn`, not fail.
- `docs/board-setup.md` (short): clone on the board, git identity, push credentials (deploy key or token), the one command. Serra and Talha should be able to follow it.
- Tests on the PC: doctor with a fake root directory (fixture tree) for present, missing and unreadable cases; summary line count limit.
- End state "awaiting board": STATUS names the command and the expected last line.

**Done when:** check clean; `python3 -m gemlift.onboard.doctor` runs on the PC without error (items unknown); pushed; STATUS says "awaiting board".

**Out of scope:** running any model, SSH from the PC, self-hosted runner.
