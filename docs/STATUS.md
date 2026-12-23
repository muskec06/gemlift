# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** [phase-4/04-phase4-gate](steps/phase-4/04-phase4-gate.md) (no board needed). As soon as a results/ folder exists: [phase-0/05b-phase0-gate](steps/phase-0/05b-phase0-gate.md)
**Report counter:** 3/4 finished steps (interim report at 4; phase report at phase end)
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

## Phase 4 — Package (started ahead of the earlier gates)

| Step | State |
| --- | --- |
| [01-detect-app](steps/phase-4/01-detect-app.md) | done |
| [02-deb-builder](steps/phase-4/02-deb-builder.md) | done |
| [03-install-test](steps/phase-4/03-install-test.md) | done |
| [04-phase4-gate](steps/phase-4/04-phase4-gate.md) | pending |

## Handoff notes (last 3)

### phase-4/01-detect-app, 02-deb-builder, 03-install-test — done (this commit)
- What exists: gemlift/apps/detect.py, gemlift/boxes.py (moved out of accuracy.py), gemlift/package.py (`build`), CLI `package`, `slow` test in ubuntu:22.04; board-test also runs models of installed gemlift packages.
- Next step will use: `/usr/bin/gemlift-<name> <images> --draw --out <folder>`.
- Run: `uv run gemlift package examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --version 1.0.0 --maintainer "Name <mail>"`
- Decision: D-041 to D-043.
- Open/problem: the clean install found two faults with Ubuntu's Pillow 9.0.1, both fixed. preprocess.py changed, so artifacts get a new key: compile again.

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

## Tried and rejected
- YOLOX-nano in 16 bit with 20 images, to explain its 0.803 correlation: not finished after 17 minutes, stopped. Try 5 images first.
