# 05 — Phase 0 gate

**Goal:** First green board run on record; phase 1 prepared.

**To do**
- Read the newest `results/t3-gem-o1/*/summary.txt`. If none exists, the gate stays "awaiting board": write the command for the owner in STATUS and stop.
- Fix what the run shows (doctor items wrong or unknown on the real board). Each fix needs a new board run; ask for it in the handoff note.
- Replace "confirm" marks in the board profile and PROJECT.md section 4 with the measured values (image, SDK, Python).
- Phase report (docs/reports/, TEMPLATE.md).
- STATUS: move the phase 0 table and old handoff notes to docs/history/phase-0.md; write phase 1 step files from PROJECT.md section 6 and docs/ecosystem.md; build the phase 1 table.
- Update "Current phase" in CLAUDE.md.

**Done when:** a results folder with `board-test: OK` is committed; profile has no "confirm" marks; report committed; STATUS points to phase-1/01; pushed.

**Out of scope:** new features, compile.
