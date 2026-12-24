# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** the first pending step of phase 7. When a results/ folder exists: gates [0/05b](steps/phase-0/05b-phase0-gate.md), [1/05](steps/phase-1/05-phase1-gate.md), [2/05](steps/phase-2/05-phase2-gate.md), [3/04](steps/phase-3/04-phase3-gate.md), [4/04](steps/phase-4/04-phase4-gate.md), [5/03](steps/phase-5/03-phase5-gate.md), in this order. Second board: [6/02](steps/phase-6/02-second-board.md).
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** [2026-12-23 phases 4 to 6 interim](reports/2026-12-23-phase-5-interim.md)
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

## Phase 5 — Guides and upstream (started ahead of the earlier gates)

| Step | State |
| --- | --- |
| [01-guides](steps/phase-5/01-guides.md) | done |
| [02-upstream-proposals](steps/phase-5/02-upstream-proposals.md) | done, nothing sent |
| [03-phase5-gate](steps/phase-5/03-phase5-gate.md) | pending |

## Phase 6 — Second board

| Step | State |
| --- | --- |
| [01-interface-review](steps/phase-6/01-interface-review.md) | done |
| [02-second-board](steps/phase-6/02-second-board.md) | profile written, awaiting board |

## Phase 7 — Wider use (ahead of the open gates, D-059)

| Step | State |
| --- | --- |
| [01-classification-package](steps/phase-7/01-classification-package.md) | done |
| [02-try-command](steps/phase-7/02-try-command.md) | done |
| [03-classification-accuracy](steps/phase-7/03-classification-accuracy.md) | done |
| [04-yolox-output](steps/phase-7/04-yolox-output.md) | done |
| [05-model-page](steps/phase-7/05-model-page.md) | pending |

## Handoff notes (last 3)

### phase-7/04 raw YOLOX output — done (this commit)
- What exists: gemlift/boxes.py (`read_boxes(layout, ...)`), `detection.format: yolox`, `score_boxes_on_pc` used by `tune`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy examples/yolox-nano/gemlift.yaml artifacts/yolox-nano/<key> --on cpu` (mAP@0.5 0.489)
- Board: after "Once" in docs/board-setup.md, `git pull && bash scripts/board-test.sh --push --sudo`; expect `board-test: OK`. All open gates wait for it.
- Decision: D-062.
- Open/problem: YOLOX-nano stays unusable in 8 bit (0.008; one scale per channel 0.15); 16 bit takes the compiler very long.

### phase-7/03 accuracy of classification — done (this commit)
- What exists: gemlift/top.py (`folder_classes`, `top_scores`); gemlift/scoring.py (`Test.truth`, `Test.input_id`, `image_outputs`); `compare` judges top_1 and top_5.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy <gemlift.yaml with test_set: photos> artifacts/<name>/<key> --on emulation`
- Decision: D-061.

### phase-7/02 `try` — done (this commit)
- What exists: gemlift/answers.py (`check`, `image_outputs`, `class_names`, `answer`), command `try --on emulation|cpu|board --draw`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift try examples/mobilenet-v2/gemlift.yaml artifacts/mobilenet-v2/<key> --image photo.jpg`
- Decision: none.

## Tried and rejected
- Making YOLOX-nano usable: 0 of 307 confident places survive in 8 bit, 36 with one scale per channel, same with basic calibration. Cause: weight ranges in depthwise Conv_44 differ 350 times between channels. 16 bit: not finished after 17 minutes; the first three blocks alone not within 80 s.
