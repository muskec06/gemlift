# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** [phase-1/03-compile-sample](steps/phase-1/03-compile-sample.md) (no board needed); as soon as a results/ folder exists: [phase-0/05b-phase0-gate](steps/phase-0/05b-phase0-gate.md)
**Report counter:** 3/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** [2026-12-23 phase 0 interim](reports/2026-12-23-phase-0-interim.md)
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
| [03a-compile-command](steps/phase-1/03a-compile-command.md) | pending |
| [03b-calibration-images](steps/phase-1/03b-calibration-images.md) | pending |
| [04-artifact-layout](steps/phase-1/04-artifact-layout.md) | pending |
| [05-phase1-gate](steps/phase-1/05-phase1-gate.md) | pending |

## Handoff notes (last 3)

### 1/01b-vendor-container — done (78bd7d0)
- What exists: backends/tidl/toolchain.py (`run_worker(vendor_dir, arguments, mounts, log) -> dict`, `unpack`, `docker_command`), tidl/worker.py (runs in the container), tidl/container/, `ToolchainError`, CLI `vendor check`.
- Next step will use: `run_worker` with a new worker command; mounts are {container path: (host path, writable)}.
- Run: `uv run gemlift vendor check` (cloud session: start `dockerd` first). Result here: "ONNX Runtime 1.15.0 with TIDLCompilationProvider: OK".
- Decision: D-023; behind a TLS proxy the PC's CA file (PIP_CERT or SSL_CERT_FILE) is passed as a build secret.

### 1/01a-vendor-pinning — done (944c0a7)
- What exists: gemlift/download.py (`download(url, target, sha256)`), gemlift/backends/vendor.py (`VendorSet.path|state|fetch|record`), tidl/vendor.yaml + vendor.sha256 (both files recorded), CLI `vendor status|fetch|record`, examples/yolox-nano-lite.
- Next step will use: `get_backend("tidl").vendor()`, vendor/tidl/11_00_06_00/.
- Run: `uv run gemlift vendor fetch && uv run gemlift vendor status`
- Decision: D-020 (cloud sessions can download and run Docker after all), D-021 (nano-lite is the sample), D-022.
- Open/problem: nano-lite's detection post-processing (22 nodes) is expected on the CPU; TI's zoo offloads it with a separate prototxt, to be handled in 1/03.

### 1/02-support-report — done (6e7e25e)
- What exists: gemlift/model/graph.py (`read_graph(path) -> Graph`, `input_problems`), gemlift/backends (`get_backend(name).support_report(graph) -> SupportReport`), backends/tidl/operators.yaml + support.py, `fetched_model()`, CLI `model support [--json]`.
- Next step will use: gemlift/model/fetch.py download code; gemlift/backends/tidl/.
- Run: `uv run gemlift model fetch examples/yolox-nano/gemlift.yaml && uv run gemlift model support examples/yolox-nano/gemlift.yaml`
- Decision: D-018, D-019.
- Open/problem: YOLOX-nano has 11 of 369 nodes marked doubtful (8 stride-2 Slice of the Focus block, 3 large MaxPool); only the compile (1/03) settles them.

## Tried and rejected
- (none)
