# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** every open step waits for the owner. When a results/ folder exists: gates [0/05b](steps/phase-0/05b-phase0-gate.md), [1/05](steps/phase-1/05-phase1-gate.md), [2/05](steps/phase-2/05-phase2-gate.md), [3/04](steps/phase-3/04-phase3-gate.md), [4/04](steps/phase-4/04-phase4-gate.md), [5/03](steps/phase-5/03-phase5-gate.md), in this order. Second board: [6/02](steps/phase-6/02-second-board.md).
**Report counter:** 1/4 finished steps (interim report at 4; phase report at phase end)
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

## Handoff notes (last 3)

### phase-0/04 follow-up, phase-6/02 profile — awaiting board (this commit)
- What exists: gemlift/onboard/reference.py (`stage`): the board test also runs the compiled model of the image; failed runs put their log into summary.json (`failures`); boards/beagley-ai/profile.yaml.
- Checked with T3's real arm64 packages under QEMU, up to the hardware: docs/ecosystem.md, "Board packages".
- Next step will use: results/ of the first board run; `model yolox-nano-lite-from-image/vendor` says whether the setup works.
- Board: docs/board-setup.md, section "Once" only, then `git pull && bash scripts/board-test.sh --push --sudo`; expect `push: OK` and `board-test: OK`.
- `run`, `measure`, `accuracy` with `--sudo` ask for the board's password (`ask_password` in remote_run.py); doctor reads the image version from `checks.image_file`.
- Photos stored sideways (EXIF) are turned (`open_upright` in preprocess.py); the application gives its results to the user who called sudo. Artifacts compiled before get a new key: compile again.
- Decision: D-047, D-048 (replaces D-045), D-049.

### phase-5/01-guides, 02-upstream-proposals, phase-6/01-interface-review — done (this commit)
- What exists: docs/en, docs/tr, tests/test_guides.py, docs/upstream.md (nothing sent), docs/second-board.md; `compile` refuses an SDK the vendor release is not for (`sdk` in vendor.yaml).
- Next step will use: results/ of the first board run.
- Run: `uv run pytest -q tests/test_guides.py`
- Board: docs/board-setup.md, then `git pull && bash scripts/board-test.sh --push --sudo`; expect `push: OK` and `board-test: OK`.
- Decision: D-044 to D-046. `compile` warns under 0.95 correlation; a stopped gemlift now stops its container.
- Open/problem: owner decisions open: upstream proposals, second board, camera version of the application.

### phase-4/01-detect-app, 02-deb-builder, 03-install-test — done (this commit)
- What exists: gemlift/apps/detect.py, gemlift/boxes.py (moved out of accuracy.py), gemlift/package.py (`build`), CLI `package`, `slow` test in ubuntu:22.04; board-test also runs models of installed gemlift packages.
- Next step will use: `/usr/bin/gemlift-<name> <images> --draw --out <folder>`.
- Run: `uv run gemlift package examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --version 1.0.0 --maintainer "Name <mail>"`
- Decision: D-041 to D-043.
- Open/problem: the clean install found two faults with Ubuntu's Pillow 9.0.1, both fixed. preprocess.py changed, so artifacts get a new key: compile again.

## Tried and rejected
- Making YOLOX-nano usable: 0 of 307 confident places survive in 8 bit, 36 with one scale per channel, same with basic calibration. Cause: weight ranges in depthwise Conv_44 differ 350 times between channels. 16 bit: not finished after 17 minutes; the first three blocks alone not within 80 s.
