# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** [phase-2/02-onboard-runner](steps/phase-2/02-onboard-runner.md) (no board needed). As soon as a results/ folder exists: [phase-0/05b-phase0-gate](steps/phase-0/05b-phase0-gate.md)
**Report counter:** 2/4 finished steps (interim report at 4; phase report at phase end)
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
| [03b-calibration-images](steps/phase-1/03b-calibration-images.md) | done |
| [04-artifact-layout](steps/phase-1/04-artifact-layout.md) | done |
| [05-phase1-gate](steps/phase-1/05-phase1-gate.md) | pending |

## Phase 2 — Deploy and run (started ahead of the earlier gates)

| Step | State |
| --- | --- |
| [01-ssh-deploy](steps/phase-2/01-ssh-deploy.md) | done |
| [02-onboard-runner](steps/phase-2/02-onboard-runner.md) | pending |
| [03-run-command](steps/phase-2/03-run-command.md) | pending |
| [04-board-test-models](steps/phase-2/04-board-test-models.md) | pending |
| [05-phase2-gate](steps/phase-2/05-phase2-gate.md) | pending |

## Handoff notes (last 3)

### phase-2/01-ssh-deploy — done (this commit)
- What exists: gemlift/deploy.py (`Remote(host, user).run(script, stdin)`, `deploy(folder, remote)`, `code_archive`, `lib_folder`, `remote_folder`), gemlift/onboard/receive.py, tests/conftest.py (`board` fixture tree).
- Next step will use: `code_archive` (the backend's on-board file joins it), `read_record`.
- Run: `uv run gemlift deploy artifacts/<name>/<key> --host <board>`
- Decision: D-031, D-032.
- Open/problem: tried against a real SSH server on a PC with an imitated board tree, never on the board.

### phase-1/03b-calibration-images — done (this commit)
- What exists: gemlift/preprocess.py (`load_image`, `normalize`), model/images.py (`fetch_images`, `image_paths`, `digest`), `compare_detections` in worker.py, examples/datasets/coco-calibration.yaml.
- Next step will use: `load_image` needs numpy and Pillow, so on-board code (standard library only, D-006) cannot import it yet; decide in the step that runs a model on the board.
- Run: `uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml` (after `model fetch`, `vendor fetch`; about 4 minutes).
- Result (PC emulation, 10 of the 20 calibration images, not accuracy): nano-lite 280 of 280 nodes, 81 of 83 confident CPU boxes also in emulation, 29 of 29 the other way. nano 358 of 367 nodes, lowest output correlation 0.803.
- Decision: D-027 to D-030.
- Open/problem: yolox-nano's 0.803 is not explained; 8-bit quantization is a guess. Nothing has run on the board.

### 1/03a-compile-command — done (427d13e)
- What exists: gemlift/compile.py (`compile_manifest(...) -> Compiled(folder, record, reused)`), backends/tidl/compiler.py + worker.py, `CompileRequest`/`CompileResult`, manifest `compile` section, CLI `compile --random-calibration N`.
- Next step will use: `_random_inputs` in worker.py is where image input goes; `calibration_set` in the manifest.
- Run: `uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml --random-calibration 2` (after `model fetch`, `vendor fetch`; Docker running)
- Decision: D-024, D-025, D-026.
- Open/problem: nano-lite's output is not checked: on random input emulation and CPU return different numbers of detections.

## Tried and rejected
- (none)
