# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** [phase-1/02-support-report](steps/phase-1/02-support-report.md) (no board needed); as soon as a results/ folder exists: [phase-0/05b-phase0-gate](steps/phase-0/05b-phase0-gate.md)
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** [2026-12-23 phase 0 interim](reports/2026-12-23-phase-0-interim.md)
**Last board run:** none
**Finished phases:** none

## Phase 0 — Foundation

| Step | State |
| --- | --- |
| [01-ecosystem-survey](steps/phase-0/01-ecosystem-survey.md) | done |
| [02-board-profile](steps/phase-0/02-board-profile.md) | done |
| [03-model-manifest](steps/phase-0/03-model-manifest.md) | done |
| [04-board-test](steps/phase-0/04-board-test.md) | awaiting board |
| [05a-phase1-steps](steps/phase-0/05a-phase1-steps.md) | done |
| [05b-phase0-gate](steps/phase-0/05b-phase0-gate.md) | awaiting board |

## Phase 1 — Compile (started ahead of the phase 0 gate)

| Step | State |
| --- | --- |
| [01a-vendor-pinning](steps/phase-1/01a-vendor-pinning.md) | pending |
| [01b-vendor-container](steps/phase-1/01b-vendor-container.md) | pending |
| [02-support-report](steps/phase-1/02-support-report.md) | pending |
| [03-compile-sample](steps/phase-1/03-compile-sample.md) | pending |
| [04-artifact-layout](steps/phase-1/04-artifact-layout.md) | pending |
| [05-phase1-gate](steps/phase-1/05-phase1-gate.md) | pending |

## Handoff notes (last 3)

### 05a-phase1-steps — done (this commit)
- What exists: docs/steps/phase-1/ (six step files), 05 split into 05a/05b, interim report.
- Next step will use: phase-1/02 needs only `load_manifest`/`fetch_model`; order until the board and PC runs arrive: 1/02, 1/01a, 1/04.
- Run: read docs/steps/phase-1/

### 04-board-test — awaiting board (93225e3)
- What exists: gemlift/onboard/doctor.py (`Doctor(profile, root).run() -> list[Item]`, `diagnose()`), onboard/board_test.py (`summary_lines`), onboard/profile.py (`read_profile`), scripts/board-test.sh, docs/board-setup.md, `gemlift doctor`.
- Next step will use: newest results/t3-gem-o1/*/summary.txt; items os, image, kernel, python, sdk.
- Run: `python3 -m gemlift.onboard.doctor` (on a PC most items are "unknown")
- Board: once docs/board-setup.md, then `git pull && bash scripts/board-test.sh --push`; expected last line `board-test: OK`, `push: OK` above it.
- Decision: D-015, D-016.
- Open/problem: library paths come from docs and team notes, not from our board; `image` will probably be "unknown" (no known source for the version).

### 03-model-manifest — done (ac2d885)
- What exists: gemlift/model (`load_manifest(path)`, `fetch_model(manifest, models_dir) -> FetchResult(path, downloaded)`, `FetchError`), CLI `model check|fetch`, examples/yolox-nano/gemlift.yaml.
- Next step will use: `checks` and `reference_env` in boards/t3-gem-o1/profile.yaml.
- Run: `uv run gemlift model check examples/yolox-nano/gemlift.yaml`
- Decision: D-014 (public YOLOX-nano instead of TI's nano-lite); `target.sdk` must equal the profile's reference SDK.
- Open/problem: the lite model's SHA256 must come from the owner's PC; needed before the phase 3 baseline.

## Tried and rejected
- (none)
