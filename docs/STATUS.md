# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** if a results/ folder exists: [phase-0/05b-phase0-gate](steps/phase-0/05b-phase0-gate.md). If the owner answered the two questions in it: [phase-1/03b-calibration-images](steps/phase-1/03b-calibration-images.md). Every open step waits for one of these.
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** [2026-12-23 phase 1 interim](reports/2026-12-23-phase-1-interim.md)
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
| [01a-vendor-pinning](steps/phase-1/01a-vendor-pinning.md) | done |
| [01b-vendor-container](steps/phase-1/01b-vendor-container.md) | done |
| [02-support-report](steps/phase-1/02-support-report.md) | done |
| [03a-compile-command](steps/phase-1/03a-compile-command.md) | done |
| [03b-calibration-images](steps/phase-1/03b-calibration-images.md) | pending |
| [04-artifact-layout](steps/phase-1/04-artifact-layout.md) | done |
| [05-phase1-gate](steps/phase-1/05-phase1-gate.md) | pending |

## Handoff notes (last 3)

### 1/03a-compile-command — done (427d13e)
- What exists: gemlift/compile.py (`compile_manifest(...) -> Compiled(folder, record, reused)`), backends/tidl/compiler.py + worker.py, `CompileRequest`/`CompileResult`, manifest `compile` section, CLI `compile --random-calibration N`.
- Next step will use: `_random_inputs` in worker.py is where image input goes; `calibration_set` in the manifest.
- Run: `uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml --random-calibration 2` (after `model fetch`, `vendor fetch`; Docker running)
- Decision: D-024, D-025, D-026.
- Open/problem: nano-lite's output is not checked: on random input emulation and CPU return different numbers of detections.

### 1/04-artifact-layout — done (284431c)
- What exists: gemlift/onboard/artifact.py (`make_key(inputs)`, `write_record(folder, record)`, `read_record(folder, board, sdk)`, `ArtifactError`), standard library only.
- Next step will use: these three; `toolchain.run_worker`.
- Run: `uv run pytest -q tests/test_artifact.py`
- Decision: 03 split: 03a needs no owner decision, 03b needs calibration images and an image library.
- Open/problem: tried by hand: the compile needs `--shm-size` (Docker's 64 MB ends in a bus error); YOLOX-nano then compiles in 13 s, 358 of 367 nodes offloaded in 2 subgraphs.

### 1/01b-vendor-container — done (78bd7d0)
- What exists: backends/tidl/toolchain.py (`run_worker(vendor_dir, arguments, mounts, log) -> dict`, `unpack`, `docker_command`), tidl/worker.py (runs in the container), tidl/container/, `ToolchainError`, CLI `vendor check`.
- Next step will use: `run_worker` with a new worker command; mounts are {container path: (host path, writable)}.
- Run: `uv run gemlift vendor check` (cloud session: start `dockerd` first). Result here: "ONNX Runtime 1.15.0 with TIDLCompilationProvider: OK".
- Decision: D-023; behind a TLS proxy the PC's CA file (PIP_CERT or SSL_CERT_FILE) is passed as a build secret.

## Tried and rejected
- (none)
