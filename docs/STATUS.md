# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** waits for the owner: the board run (command in the 2/04 note below or in docs/board-setup.md) for the gates [0/05b](steps/phase-0/05b-phase0-gate.md), [1/05](steps/phase-1/05-phase1-gate.md), [2/05](steps/phase-2/05-phase2-gate.md), [3/04](steps/phase-3/04-phase3-gate.md); and what application phase 4 packages.
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** [2026-12-23 phase 3 interim](reports/2026-12-23-phase-3-interim.md)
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
| [02-onboard-runner](steps/phase-2/02-onboard-runner.md) | done |
| [03-run-command](steps/phase-2/03-run-command.md) | done |
| [04-board-test-models](steps/phase-2/04-board-test-models.md) | done |
| [05-phase2-gate](steps/phase-2/05-phase2-gate.md) | pending |

## Phase 3 — Measure (started ahead of the earlier gates)

| Step | State |
| --- | --- |
| [01-latency](steps/phase-3/01-latency.md) | done |
| [02-labelled-set](steps/phase-3/02-labelled-set.md) | done |
| [03-baseline](steps/phase-3/03-baseline.md) | done |
| [04-phase3-gate](steps/phase-3/04-phase3-gate.md) | pending |

## Handoff notes (last 3)

### phase-3/02-labelled-set and 03-baseline — done (this commit)
- What exists: gemlift/accuracy.py (`evaluate`, `read_coco`, `read_boxes_labels`), scoring.py (`load_test`, `run_on_pc`, `score_outputs`), baseline.py (`compare`, `write_baseline`), backends/tidl/predict.py, manifest section `detection`, CLI `accuracy` and `compare`.
- Next step will use: `gemlift compare <measurements.json> <baseline.yaml> --create`.
- Run: `uv run gemlift accuracy examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --on emulation`
- Result (PC, 100 images, mAP@0.5 / 0.5:0.95): CPU 0.473 / 0.304; CPU without boxes under score 0.3: 0.365 / 0.246; emulation 0.365 / 0.223.
- Decision: D-038 to D-040.
- Open/problem: the zoo's prototxt drops boxes scored under 0.3; that, not quantization, explains the lower mAP@0.5. A lower threshold is a manifest change for the owner to weigh (more boxes, maybe slower).

### phase-3/01-latency — done (this commit)
- What exists: `time_model` in onboard/run.py (`--repeat`, `--warmup`), gemlift/report.py (`Report`, `Measurement`, `timing_measurements`, `make_report`, `write_report`, `report_text`), CLI `measure`.
- Next step will use: `make_report(run, measurements, input_id, commit)` with accuracy measurements.
- Run: `uv run gemlift measure artifacts/<name>/<key> --host <board> --runs 50 --sudo`
- Decision: D-037.
- Open/problem: `measure --sudo` over SSH needs passwordless sudo on the board; if that is not set, use the board test for now. No real latency exists yet.

### phase-2/04-board-test-models — done (this commit)
- What exists: `run_models(deployed, sudo, root)` in gemlift/onboard/board_test.py, `board-test.sh --sudo`, 300 s limit per model in launch.py, summary.json fields `items` (was `doctor`) and `runs`.
- Next step will use: `model ...` lines of summary.txt.
- Board: docs/board-setup.md once, deploy yolox-nano-lite from the PC, then `git pull && bash scripts/board-test.sh --push --sudo`; expect `push: OK`, `board-test: OK` and a line `ok model yolox-nano-lite/... as root: accelerator`.
- Decision: D-036. One board run serves the gates 0/05b, 1/05 and 2/05.

## Tried and rejected
- YOLOX-nano in 16 bit with 20 images, to explain its 0.803 correlation: not finished after 17 minutes, stopped. Try 5 images first.
