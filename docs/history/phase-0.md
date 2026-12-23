# Phase 0 — older handoff notes

### skeleton — done (initial commit)
- What exists: package `gemlift/` (cli.py: `--version`, `doctor` placeholder), scripts/setup.sh, scripts/check.sh, scripts/progress.py, scripts/board-test.sh (placeholder), boards/t3-gem-o1/profile.yaml (draft), CI.
- Next step will use: docs/PROJECT.md section 4 facts, to be confirmed.
- Run: `bash scripts/setup.sh && bash scripts/check.sh`
- Decision: D-001 to D-011 from planning.

### 01-ecosystem-survey — done (16ba620)
- What exists: docs/ecosystem.md (overlap tables, versions, what is left for gemlift); PROJECT.md section 4 facts marked.
- Next step will use: package names `t3-gem-o1-edgeai`, `t3-edgeai-firmware`; env file `/opt/t3-edgeai-env`; SDK 11_00_00.
- Run: read docs/ecosystem.md
- Decision: D-012 (edgeai-tidl-tools 11_00_06_00, not TIDLRunner), D-013 (vendor downloads on the owner's PC).
- Open/problem: TIDLRunner overlaps phases 1 and 3 from SDK 11.1 on; the project's reason stands while the board is on 11.0.

### 02-board-profile — done (430bd4a)
- What exists: gemlift/schema.py (`load_yaml(path, Model)`, `SchemaError.problems`, `Strict`), gemlift/board (`BoardProfile`, `load_profile(id)`, `list_profiles()`), CLI `board list|show [--json]`.
- Next step will use: `load_yaml`, `load_profile` to check the manifest's target board.
- Run: `uv run gemlift board show t3-gem-o1`
- Decision: profile has `checks` (what doctor looks for) and `confirm` (fields not yet measured); boards/ ships in the wheel as gemlift/_boards.

### 03-model-manifest — done (ac2d885)
- What exists: gemlift/model (`load_manifest(path)`, `fetch_model(manifest, models_dir) -> FetchResult(path, downloaded)`, `FetchError`), CLI `model check|fetch`, examples/yolox-nano/gemlift.yaml.
- Next step will use: `checks` and `reference_env` in boards/t3-gem-o1/profile.yaml.
- Run: `uv run gemlift model check examples/yolox-nano/gemlift.yaml`
- Decision: D-014 (public YOLOX-nano instead of TI's nano-lite); `target.sdk` must equal the profile's reference SDK.
- Open/problem: the lite model's SHA256 must come from the owner's PC; needed before the phase 3 baseline.

### 04-board-test — awaiting board (93225e3)
- What exists: gemlift/onboard/doctor.py (`Doctor(profile, root).run() -> list[Item]`, `diagnose()`), onboard/board_test.py (`summary_lines`), onboard/profile.py (`read_profile`), scripts/board-test.sh, docs/board-setup.md, `gemlift doctor`.
- Next step will use: newest results/t3-gem-o1/*/summary.txt; items os, image, kernel, python, sdk.
- Run: `python3 -m gemlift.onboard.doctor` (on a PC most items are "unknown")
- Board: once docs/board-setup.md, then `git pull && bash scripts/board-test.sh --push`; expected last line `board-test: OK`, `push: OK` above it.
- Decision: D-015, D-016.
- Open/problem: library paths come from docs and team notes, not from our board; `image` will probably be "unknown" (no known source for the version).

### 05a-phase1-steps — done (this commit)
- What exists: docs/steps/phase-1/ (six step files), 05 split into 05a/05b, interim report.
- Next step will use: phase-1/02 needs only `load_manifest`/`fetch_model`; order until the board and PC runs arrive: 1/02, 1/01a, 1/04.
- Run: read docs/steps/phase-1/

### 1/02-support-report — done (6e7e25e)
- What exists: gemlift/model/graph.py (`read_graph(path) -> Graph`, `input_problems`), gemlift/backends (`get_backend(name).support_report(graph) -> SupportReport`), backends/tidl/operators.yaml + support.py, `fetched_model()`, CLI `model support [--json]`.
- Next step will use: gemlift/model/fetch.py download code; gemlift/backends/tidl/.
- Run: `uv run gemlift model fetch examples/yolox-nano/gemlift.yaml && uv run gemlift model support examples/yolox-nano/gemlift.yaml`
- Decision: D-018, D-019.
- Open/problem: YOLOX-nano has 11 of 369 nodes marked doubtful (8 stride-2 Slice of the Focus block, 3 large MaxPool); only the compile (1/03) settles them.
