# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** [phase-0/05-phase0-gate](steps/phase-0/05-phase0-gate.md) — needs the board run below
**Report counter:** 3/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** none
**Last board run:** none
**Finished phases:** none

## Phase 0 — Foundation

| Step | State |
| --- | --- |
| [01-ecosystem-survey](steps/phase-0/01-ecosystem-survey.md) | done |
| [02-board-profile](steps/phase-0/02-board-profile.md) | done |
| [03-model-manifest](steps/phase-0/03-model-manifest.md) | done |
| [04-board-test](steps/phase-0/04-board-test.md) | awaiting board |
| [05-phase0-gate](steps/phase-0/05-phase0-gate.md) | pending |

## Handoff notes (last 3)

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

### 02-board-profile — done (430bd4a)
- What exists: gemlift/schema.py (`load_yaml(path, Model)`, `SchemaError.problems`, `Strict`), gemlift/board (`BoardProfile`, `load_profile(id)`, `list_profiles()`), CLI `board list|show [--json]`.
- Next step will use: `load_yaml`, `load_profile` to check the manifest's target board.
- Run: `uv run gemlift board show t3-gem-o1`
- Decision: profile has `checks` (what doctor looks for) and `confirm` (fields not yet measured); boards/ ships in the wheel as gemlift/_boards.

## Tried and rejected
- (none)
