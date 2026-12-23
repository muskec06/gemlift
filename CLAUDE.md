# gemlift — Claude Code rules

gemlift is a command line workflow for Edge AI on the T3 Gemstone O1 board:
compile a model on a PC, deploy it to the board, measure it there and package
it. It wraps the vendor tools; it does not replace them. Goal: make the board
easy for developers and for people who prepare its base packages, with
Turkish and English guides. Detail: docs/PROJECT.md (never read top to bottom,
see below).

## Scope guard (most important rule)
- gemlift wraps TI tools (edgeai-tidl-tools, TIDLRunner). It never
  redistributes their binaries, model zoo files or SDK images: they are
  downloaded at setup into vendor/ (git-ignored), with version and SHA256
  recorded.
- It does not build OS images, kernels or bootloaders. That is the official
  T3 Gemstone SDK. Improvements there go upstream as pull requests.
- No cloud or remote service during inference.
- Independent community project: never write "official" or imply T3
  Foundation or TI endorsement in code, docs or README.
- A step is "board verified" only when a results/ folder from the real board
  says so. Never write that something works on the board from a PC run.
- New dependencies must be MIT/BSD/Apache-2.0/PSF; anything else: stop and ask.
  Approved by the owner: Pillow (MIT-CMU, D-027).

## Core rules
- Only gemlift/backends/ knows a vendor toolchain and only boards/<id>/
  knows a board. Everything else uses the profile and backend interfaces.
- Code under gemlift/onboard/ and scripts/board-test.sh runs on the board:
  Python 3.10, standard library only, no pip install (D-006).
- Every model is described by a manifest: source URL, SHA256, license,
  input shape, target board, SDK version. No manifest, no compile.
- Every measurement carries: board id, image and SDK version, commit, model
  SHA256, where it ran (accelerator or CPU), value, unit, sample count.
- Accelerator use is verified, never assumed: a run that falls back to CPU is
  reported as CPU.
- Deterministic output: same inputs give the same report in the same order.
- models/, artifacts/, vendor/, out/ are never committed. No secrets.
- Tests that need vendor tools carry `slow`; tests that need the board carry
  `board`. Both are skipped by scripts/check.sh.

## Tools
- Python >= 3.10 (target 3.10), uv, single package `gemlift/`, ruff, pytest,
  pyright (strict on gemlift/), pydantic v2, typer, pyyaml.
- Docker for vendor toolchains on the PC (optional; `slow` tests).
- Header for every source file:
  `# SPDX-License-Identifier: Apache-2.0`
  `# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli`

## Commands
- bash scripts/setup.sh    (container is temporary: run at the START of every session)
- bash scripts/check.sh    (ruff + pyright + fast tests; prints summaries only)
- uv run gemlift --help
- python3 scripts/progress.py    (progress summary; raw data for reports)
- bash scripts/board-test.sh --push    (ON THE BOARD, run by the owner)

## Board loop (how board tests reach a session)
The session has no access to the board. The owner runs
`bash scripts/board-test.sh --push` on the board; it writes
`results/<board-id>/<YYYY-MM-DD>-<commit>/summary.txt` and `summary.json`
and pushes them. The next session reads only `summary.txt` of the newest run.
- A step that needs the board ends in state "awaiting board": code pushed,
  STATUS says exactly which command the owner runs and what to expect.
- Do not wait for the board inside a session. Continue with the next step
  that does not depend on it; the gate step checks the results.
- A red board run is handled first in the next session.

## Session routine

### Reading order (only these)
1. docs/STATUS.md — next step and the latest handoff notes
2. docs/DECISIONS.md — permanent decisions
3. docs/steps/<phase>/<NN>-*.md — definition of the step
4. Newest results/<board-id>/*/summary.txt, if the step depends on the board
5. Code files named in the handoff note and the files you will touch
Do not read docs/PROJECT.md top to bottom; grep the section you need.
Do not scan the whole repo.

### One step
- Each session does ONE step. Do not touch what the step file lists under
  "Out of scope".
- If a step is too big for one session, split the step file into NNa/NNb,
  add both to STATUS, do only NNa.
- When unsure, take the most reasonable option, write it in the handoff note
  and continue. A choice with lasting effect also goes into DECISIONS.md.
- Stop and ask where a product, cost, external service or license decision is
  needed, and before anything is published outside this repo (pull requests
  to other repos, posts, package uploads).

### Token discipline
- Read files in a targeted way (grep, line ranges); never read the same file
  twice.
- `pytest -q`, `ruff check --quiet`; write long logs to /tmp and look only at
  the last lines or the errors. scripts/check.sh already does this.
- Never read large files (models, artifacts, lock files, vendor logs, build
  output). Use a short command that prints counts or a summary.
- Final message to the user: at most 10 lines — what was done, test status,
  commit hash, next step, and the board command if one is awaited. Do not
  repeat code or file contents.

### main is always green
- Push to main only when tests, ruff and pyright are clean. No pull requests.
- When a step is finished: check → commit → `git push origin main`.

### Unfinished step
Before stopping because context is nearly full or a problem cannot be solved:
- Tests green: commit + push main; mark the step "partial" in STATUS.
- Tests red: commit + push to branch `wip/<step-name>`; on main update only
  STATUS ("partial, code on wip/<step-name>").
- In both cases write a "Left" list in the handoff note.

### Handoff note (after every step, in STATUS.md, at most 8 lines)
```
### <step-name> — done|partial|awaiting board (<commit-hash>)
- What exists: <file/module> (<key function/class>), ...
- Next step will use: <interface/signature>
- Run: <one command>
- Board: <command for the owner + expected last line, if any>
- Decision: <if any; if permanent also in DECISIONS.md>
- Open/problem: <if any>
- Left: <only for a partial step>
```

### STATUS.md upkeep (keep it small)
- STATUS.md holds only the current phase table, the LAST 3 handoff notes and
  "Tried and rejected" (at most 5 lines: approach that failed + why).
- Older handoff notes move to docs/history/<phase>.md; so does the phase
  table when the phase ends.
- The last step of each phase (the gate) also writes the step files of the
  next phase from docs/PROJECT.md section 6 and builds its table in STATUS.

### DECISIONS.md
- One line per decision: `D-NNN | date | step | decision | reason (short)`.
- A changed decision is not deleted; append "→ replaced by D-MMM".
- Past 60 lines, move replaced decisions to docs/history/decisions-archive.md.

### Reporting
- At the end of every phase (required), after every 4 finished steps, or when
  the user asks for a "rapor".
- docs/reports/YYYY-MM-DD-<phase>-<interim|phase-end>.md, at most 40 lines,
  in the docs/reports/TEMPLATE.md format. Raw data: `python3 scripts/progress.py`.
- A report is not a separate session; it goes into the same push as the step
  that triggered it.

### Language
- Everything in the repository is English: code, comments, commit messages,
  STATUS, decisions, reports. Exception: user guides under docs/tr/ are
  Turkish and mirror docs/en/ (phase 5).
- Reply to the user in Turkish.

## Current phase
Phase 0 — Foundation.
