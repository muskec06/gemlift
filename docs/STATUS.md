# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** [phase-2/04-board-test-models](steps/phase-2/04-board-test-models.md) (no board needed). As soon as a results/ folder exists: [phase-0/05b-phase0-gate](steps/phase-0/05b-phase0-gate.md)
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** [2026-12-23 phase 2 interim](reports/2026-12-23-phase-2-interim.md)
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
| [04-board-test-models](steps/phase-2/04-board-test-models.md) | pending |
| [05-phase2-gate](steps/phase-2/05-phase2-gate.md) | pending |

## Handoff notes (last 3)

### phase-2/03-run-command — done (this commit)
- What exists: gemlift/remote_run.py (`run_on_board(folder, remote, images, out, sudo)`), gemlift/onboard/launch.py (`launch(folder, out, inputs, sudo, root)`, `RunError`), CLI `run`; board_runtime.py is loaded by path (`run.load_runtime`), so it works from a git clone too.
- Next step will use: `launch` from board_test.py for every folder in ~/.gemlift/artifacts.
- Run: `uv run gemlift run artifacts/<name>/<key> --host <board> --image a.jpg`
- Decision: D-035.
- Open/problem: tested against a stand-in ssh and ONNX Runtime; never on the board.

### phase-2/02-onboard-runner — done (this commit)
- What exists: gemlift/onboard/run.py (`run_model(folder, inputs, out, root)`, `placement`, run.json), gemlift/backends/tidl/board_runtime.py (`Session`), `Backend.board_runtime()`.
- Next step will use: `python3 -m gemlift.onboard.run <folder> --inputs <dir> --out <dir>` with PYTHONPATH=lib/<hash>.
- Run: `uv run pytest -q -m slow` (Docker, vendor files)
- Decision: D-033, D-034.
- Open/problem: the timestamp and profile formats are measured in host emulation only; the board's ONNX Runtime package may differ.

### phase-2/01-ssh-deploy — done (this commit)
- What exists: gemlift/deploy.py (`Remote(host, user).run(script, stdin)`, `deploy(folder, remote)`, `code_archive`, `lib_folder`, `remote_folder`), gemlift/onboard/receive.py, tests/conftest.py (`board` fixture tree).
- Next step will use: `code_archive` (the backend's on-board file joins it), `read_record`.
- Run: `uv run gemlift deploy artifacts/<name>/<key> --host <board>`
- Decision: D-031, D-032.
- Open/problem: tried against a real SSH server on a PC with an imitated board tree, never on the board.

## Tried and rejected
- (none)
