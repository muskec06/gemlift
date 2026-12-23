# gemlift progress report — 2026-12-23 — phase 1 interim

## Summary
Both example models compile for the O1's accelerator in a pinned container,
on the PC side only; nothing has run on a board yet. Two assumptions from the
morning were wrong and are corrected: vendor downloads and Docker do work in
cloud sessions. Calibration with real images waits for two owner decisions.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 1/02 support report | 6e7e25e | Operators expected to stay on the CPU, before compiling |
| 1/01a vendor pinning | 944c0a7 | TI files pinned by URL and SHA256 |
| 1/01b vendor container | 78bd7d0 | Hash-pinned container without vendor files in it |
| 1/04 artifact layout | 284431c | Self-describing, verified artifact folders |
| 1/03a compile command | this push | `gemlift compile` with random calibration input |

## Measurements
All on the PC (host emulation), random calibration; no accuracy meaning.

| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 122 fast + 2 slow, green | 55 | green |
| Last board run (date, commit, result) | none | none | green |
| YOLOX-nano nodes for the accelerator | 358 of 367, 2 subgraphs | – | – |
| YOLOX-nano-lite nodes for the accelerator | 280 of 280, 1 subgraph | – | all |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Sample model accuracy | not measured | – | baseline ± tolerance |

## New decisions
- D-018 to D-026 (docs/DECISIONS.md).

## Risks and open points
- Nano-lite: emulation and CPU return different numbers of detections on random input, so its output is not checked yet → 1/03b with real images.
- Large MaxPool kernels of YOLOX-nano stay on the CPU → prefer nano-lite as the sample.

## Next
- 0/05b gate after the first board run; 1/03b; 1/05 gate.
- Needed from the user: the board run (docs/board-setup.md), calibration images, image library decision.
