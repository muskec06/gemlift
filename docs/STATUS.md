# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** [phase-0/03-model-manifest](steps/phase-0/03-model-manifest.md)
**Report counter:** 2/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** none
**Last board run:** none
**Finished phases:** none

## Phase 0 — Foundation

| Step | State |
| --- | --- |
| [01-ecosystem-survey](steps/phase-0/01-ecosystem-survey.md) | done |
| [02-board-profile](steps/phase-0/02-board-profile.md) | done |
| [03-model-manifest](steps/phase-0/03-model-manifest.md) | pending |
| [04-board-test](steps/phase-0/04-board-test.md) | pending |
| [05-phase0-gate](steps/phase-0/05-phase0-gate.md) | pending |

## Handoff notes (last 3)

### 02-board-profile — done (430bd4a)
- What exists: gemlift/schema.py (`load_yaml(path, Model)`, `SchemaError.problems`, `Strict`), gemlift/board (`BoardProfile`, `load_profile(id)`, `list_profiles()`), CLI `board list|show [--json]`.
- Next step will use: `load_yaml`, `load_profile` to check the manifest's target board.
- Run: `uv run gemlift board show t3-gem-o1`
- Decision: profile has `checks` (what doctor looks for) and `confirm` (fields not yet measured); boards/ ships in the wheel as gemlift/_boards.

### 01-ecosystem-survey — done (16ba620)
- What exists: docs/ecosystem.md (overlap tables, versions, what is left for gemlift); PROJECT.md section 4 facts marked.
- Next step will use: package names `t3-gem-o1-edgeai`, `t3-edgeai-firmware`; env file `/opt/t3-edgeai-env`; SDK 11_00_00.
- Run: read docs/ecosystem.md
- Decision: D-012 (edgeai-tidl-tools 11_00_06_00, not TIDLRunner), D-013 (vendor downloads on the owner's PC).
- Open/problem: TIDLRunner overlaps phases 1 and 3 from SDK 11.1 on; the project's reason stands while the board is on 11.0.

### skeleton — done (initial commit)
- What exists: package `gemlift/` (cli.py: `--version`, `doctor` placeholder), scripts/setup.sh, scripts/check.sh, scripts/progress.py, scripts/board-test.sh (placeholder), boards/t3-gem-o1/profile.yaml (draft), CI.
- Next step will use: docs/PROJECT.md section 4 facts, to be confirmed.
- Run: `bash scripts/setup.sh && bash scripts/check.sh`
- Decision: D-001 to D-011 from planning.

## Tried and rejected
- (none)
