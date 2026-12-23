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

### 1/01a-vendor-pinning — done (944c0a7)
- What exists: gemlift/download.py (`download(url, target, sha256)`), gemlift/backends/vendor.py (`VendorSet.path|state|fetch|record`), tidl/vendor.yaml + vendor.sha256 (both files recorded), CLI `vendor status|fetch|record`, examples/yolox-nano-lite.
- Next step will use: `get_backend("tidl").vendor()`, vendor/tidl/11_00_06_00/.
- Run: `uv run gemlift vendor fetch && uv run gemlift vendor status`
- Decision: D-020 (cloud sessions can download and run Docker after all), D-021 (nano-lite is the sample), D-022.
- Open/problem: nano-lite's detection post-processing (22 nodes) is expected on the CPU; TI's zoo offloads it with a separate prototxt, to be handled in 1/03.

### 1/01b-vendor-container — done (78bd7d0)
- What exists: backends/tidl/toolchain.py (`run_worker(vendor_dir, arguments, mounts, log) -> dict`, `unpack`, `docker_command`), tidl/worker.py (runs in the container), tidl/container/, `ToolchainError`, CLI `vendor check`.
- Next step will use: `run_worker` with a new worker command; mounts are {container path: (host path, writable)}.
- Run: `uv run gemlift vendor check` (cloud session: start `dockerd` first). Result here: "ONNX Runtime 1.15.0 with TIDLCompilationProvider: OK".
- Decision: D-023; behind a TLS proxy the PC's CA file (PIP_CERT or SSL_CERT_FILE) is passed as a build secret.

### 1/04-artifact-layout — done (284431c)
- What exists: gemlift/onboard/artifact.py (`make_key(inputs)`, `write_record(folder, record)`, `read_record(folder, board, sdk)`, `ArtifactError`), standard library only.
- Next step will use: these three; `toolchain.run_worker`.
- Run: `uv run pytest -q tests/test_artifact.py`
- Decision: 03 split: 03a needs no owner decision, 03b needs calibration images and an image library.
- Open/problem: tried by hand: the compile needs `--shm-size` (Docker's 64 MB ends in a bus error); YOLOX-nano then compiles in 13 s, 358 of 367 nodes offloaded in 2 subgraphs.

### 1/03a-compile-command — done (427d13e)
- What exists: gemlift/compile.py (`compile_manifest(...) -> Compiled(folder, record, reused)`), backends/tidl/compiler.py + worker.py, `CompileRequest`/`CompileResult`, manifest `compile` section, CLI `compile --random-calibration N`.
- Next step will use: `_random_inputs` in worker.py is where image input goes; `calibration_set` in the manifest.
- Run: `uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml --random-calibration 2` (after `model fetch`, `vendor fetch`; Docker running)
- Decision: D-024, D-025, D-026.
- Open/problem: nano-lite's output is not checked: on random input emulation and CPU return different numbers of detections.

### phase-1/03b-calibration-images — done (this commit)
- What exists: gemlift/preprocess.py (`load_image`, `normalize`), model/images.py (`fetch_images`, `image_paths`, `digest`), `compare_detections` in worker.py, examples/datasets/coco-calibration.yaml.
- Next step will use: `load_image` needs numpy and Pillow, so on-board code (standard library only, D-006) cannot import it yet; decide in the step that runs a model on the board.
- Run: `uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml` (after `model fetch`, `vendor fetch`; about 4 minutes).
- Result (PC emulation, 10 of the 20 calibration images, not accuracy): nano-lite 280 of 280 nodes, 81 of 83 confident CPU boxes also in emulation, 29 of 29 the other way. nano 358 of 367 nodes, lowest output correlation 0.803.
- Decision: D-027 to D-030.
- Open/problem: yolox-nano's 0.803 is not explained; 8-bit quantization is a guess. Nothing has run on the board.

### phase-2/01-ssh-deploy — done (this commit)
- What exists: gemlift/deploy.py (`Remote(host, user).run(script, stdin)`, `deploy(folder, remote)`, `code_archive`, `lib_folder`, `remote_folder`), gemlift/onboard/receive.py, tests/conftest.py (`board` fixture tree).
- Next step will use: `code_archive` (the backend's on-board file joins it), `read_record`.
- Run: `uv run gemlift deploy artifacts/<name>/<key> --host <board>`
- Decision: D-031, D-032.
- Open/problem: tried against a real SSH server on a PC with an imitated board tree, never on the board.

### phase-2/02-onboard-runner — done (this commit)
- What exists: gemlift/onboard/run.py (`run_model(folder, inputs, out, root)`, `placement`, run.json), gemlift/backends/tidl/board_runtime.py (`Session`), `Backend.board_runtime()`.
- Next step will use: `python3 -m gemlift.onboard.run <folder> --inputs <dir> --out <dir>` with PYTHONPATH=lib/<hash>.
- Run: `uv run pytest -q -m slow` (Docker, vendor files)
- Decision: D-033, D-034.
- Open/problem: the timestamp and profile formats are measured in host emulation only; the board's ONNX Runtime package may differ.

### phase-2/03-run-command — done (this commit)
- What exists: gemlift/remote_run.py (`run_on_board(folder, remote, images, out, sudo)`), gemlift/onboard/launch.py (`launch(folder, out, inputs, sudo, root)`, `RunError`), CLI `run`; board_runtime.py is loaded by path (`run.load_runtime`), so it works from a git clone too.
- Next step will use: `launch` from board_test.py for every folder in ~/.gemlift/artifacts.
- Run: `uv run gemlift run artifacts/<name>/<key> --host <board> --image a.jpg`
- Decision: D-035.
- Open/problem: tested against a stand-in ssh and ONNX Runtime; never on the board.

### phase-2/04-board-test-models — done (this commit)
- What exists: `run_models(deployed, sudo, root)` in gemlift/onboard/board_test.py, `board-test.sh --sudo`, 300 s limit per model in launch.py, summary.json fields `items` (was `doctor`) and `runs`.
- Next step will use: `model ...` lines of summary.txt.
- Board: docs/board-setup.md once, deploy yolox-nano-lite from the PC, then `git pull && bash scripts/board-test.sh --push --sudo`; expect `push: OK`, `board-test: OK` and a line `ok model yolox-nano-lite/... as root: accelerator`.
- Decision: D-036. One board run serves the gates 0/05b, 1/05 and 2/05.

### phase-3/01-latency — done (this commit)
- What exists: `time_model` in onboard/run.py (`--repeat`, `--warmup`), gemlift/report.py (`Report`, `Measurement`, `timing_measurements`, `make_report`, `write_report`, `report_text`), CLI `measure`.
- Next step will use: `make_report(run, measurements, input_id, commit)` with accuracy measurements.
- Run: `uv run gemlift measure artifacts/<name>/<key> --host <board> --runs 50 --sudo`
- Decision: D-037.
- Open/problem: `measure --sudo` over SSH needs passwordless sudo on the board; if that is not set, use the board test for now. No real latency exists yet.
