# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** the first pending step of phase 7. When a results/ folder exists: gates [0/05b](steps/phase-0/05b-phase0-gate.md), [1/05](steps/phase-1/05-phase1-gate.md), [2/05](steps/phase-2/05-phase2-gate.md), [3/04](steps/phase-3/04-phase3-gate.md), [4/04](steps/phase-4/04-phase4-gate.md), [5/03](steps/phase-5/03-phase5-gate.md), in this order. Second board: [6/02](steps/phase-6/02-second-board.md).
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

## Phase 7 — Wider use (ahead of the open gates, D-059)

| Step | State |
| --- | --- |
| [01-classification-package](steps/phase-7/01-classification-package.md) | done |
| [02-try-command](steps/phase-7/02-try-command.md) | pending |
| [03-classification-accuracy](steps/phase-7/03-classification-accuracy.md) | pending |
| [04-yolox-output](steps/phase-7/04-yolox-output.md) | pending |
| [05-model-page](steps/phase-7/05-model-page.md) | pending |

## Handoff notes (last 3)

### phase-7/01 classification in the package — done (this commit)
- What exists: gemlift/apps/shell.py (`App`, `main`) shared by apps/detect.py and apps/classify.py; gemlift/classes.py (`best_classes`, `read_labels`); manifest section `classification`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift package examples/mobilenet-v2/gemlift.yaml artifacts/mobilenet-v2/<key> --version 1.0.0 --maintainer "You <you@example.com>"`
- Board: after "Once" in docs/board-setup.md, `git pull && bash scripts/board-test.sh --push --sudo`; expect `board-test: OK`. All open gates wait for it.
- Decision: D-059, D-060.

### phase-1/01 `model init`, phase-2/02 `tune`, docs/backlog.md — done (this commit)
- What exists: gemlift/model/create.py (`build_manifest`), gemlift/tune.py (`try_settings`, `choose`), `settings_to_try` in the backend interface.
- Next step will use: results/ of the first board run; without a board, the first row of docs/backlog.md.
- Run: `uv run gemlift tune examples/mobilenet-v2/gemlift.yaml` (about 5 minutes); expect 48, 88 and 92 of 100 and `best: 16 bit`.
- Decision: D-057, D-058.

### phase-2/02 follow-up: exports of current PyTorch — done (this commit)
- What exists: `use_known_forms` in backends/tidl/worker.py; `_checked_graph` in cli.py (now also before `compile`); `newest_opset` in the backend interface; export section in docs/*/own-model.md.
- Next step will use: results/ of the first board run; the owner has no board at hand now.
- Run: `uv run pytest -q tests/test_compile.py -k forms`.
- Decision: D-056. Artifacts compiled before get a new key.
- Checked later: four models with the new defaults load in the board's own runtime under emulation, up to `/dev/mem`: `bash scripts/board-image-test.sh artifacts/<name>/<key> ...`. A fresh clone gives the same key.
- Open/problem: GlobalAveragePool over 56x56 stays on the CPU (one node in MobileNet v3 small).

## Tried and rejected
- Making YOLOX-nano usable: 0 of 307 confident places survive in 8 bit, 36 with one scale per channel, same with basic calibration. Cause: weight ranges in depthwise Conv_44 differ 350 times between channels. 16 bit: not finished after 17 minutes; the first three blocks alone not within 80 s.
