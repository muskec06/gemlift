# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** the board run (nothing pending without it; ideas in [backlog](backlog.md)). When a results/ folder exists: gates [0/05b](steps/phase-0/05b-phase0-gate.md), [1/05](steps/phase-1/05-phase1-gate.md), [2/05](steps/phase-2/05-phase2-gate.md), [3/04](steps/phase-3/04-phase3-gate.md), [4/04](steps/phase-4/04-phase4-gate.md), [5/03](steps/phase-5/03-phase5-gate.md), in this order. Second board: [6/02](steps/phase-6/02-second-board.md).
**Report counter:** 1/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** [2026-12-24 phase 9 interim](reports/2026-12-24-phase-9-interim.md)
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
| [05-model-page](steps/phase-7/05-model-page.md) | done |

## Phase 8 — Lessons from gemscout

| Step | State |
| --- | --- |
| [01-equal-thresholds](steps/phase-8/01-equal-thresholds.md) | done |
| [02-board-facts](steps/phase-8/02-board-facts.md) | done |
| [03-yolo-labels](steps/phase-8/03-yolo-labels.md) | done |
| [04-video-source](steps/phase-8/04-video-source.md) | done (camera: awaiting board) |

## Phase 9 — Small and moving objects

| Step | State |
| --- | --- |
| [01-tiles](steps/phase-9/01-tiles.md) | done |
| [02-tracking](steps/phase-9/02-tracking.md) | done |
| [03-counting](steps/phase-9/03-counting.md) | done |
| [04-events](steps/phase-9/04-events.md) | done |
| [05-pose](steps/phase-9/05-pose.md) | partial |
| [06-segmentation](steps/phase-9/06-segmentation.md) | partial |

## Handoff notes (last 3)

### phase-9/05 pose and 06 segmentation — partial (this commit)
- What exists: gemlift/classmap.py, gemlift/regions.py, apps/segment.py; `format: boxes_points`, `compile.cpu_from`; two examples.
- Next step will use: `read_class_map(outputs, size, shape, letterbox, grid)`, `Found.points`.
- Run: `uv run gemlift accuracy examples/yolox-pose-tiny-lite/gemlift.yaml artifacts/yolox-pose-tiny-lite/<key> --on emulation`
- Decision: D-072 to D-074.
- Left: accuracy of both in emulation (into both own-model.md), the slow tests with the new examples.

### phase-9/04 events — done (this commit)
- What exists: gemlift/apps/send.py (`Sender`), `--send HOST:PORT`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `<program> street.mp4 --count door=0.5,0,0.5,1 --send 192.168.7.1:9000`
- Board: after "Once" in docs/board-setup.md, `git pull && bash scripts/board-test.sh --push --sudo`; expect `board-test: OK`. All open gates wait for it.
- Decision: D-071.

### phase-9/01 tiles — done (this commit)
- What exists: gemlift/tiles.py (`cut`, `read_tiles`), manifest `detection.tiles`, `--tiles`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy <gemlift.yaml> artifacts/<name>/<key> --on cpu --tiles 2x1`
- Decision: D-068, D-069.

### phase-9/03 counting — done (this commit)
- What exists: gemlift/apps/count.py (`parse_area`, `Counts`); `--only`; lines and sums on the page.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `<program> street.mp4 --count door=0.5,0,0.5,1`
- Decision: D-070.

## Tried and rejected
- YOLOX-nano in 8 bit: mAP@0.5 0.008, 0.15 with one scale per channel. Cause: weight ranges in depthwise Conv_44 differ 350 times between channels. 16 bit works (docs/en/own-model.md, section 4).
