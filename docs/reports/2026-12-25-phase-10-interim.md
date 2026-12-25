# gemlift progress report — 2026-12-25 — phase 10 interim

## Summary
New kinds of models (joints, regions) work on the PC, and a new kind is now one module instead of
changes in seven files. Two models can run in a row in one package.
Nothing of gemlift has run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 9/04 events | f087ecd | Each counted object as JSON over the local network |
| 9/05 pose, 9/06 segmentation | 4586f20 | Two examples, from compile to package |
| 10/01 tasks | 53236ca | `gemlift/tasks/`, one module per kind of model |
| 10/02 commands | 4e9c3f8 | cli.py from 758 to 481 lines, commands unchanged |
| 10/04 chain | with this report | `package --then`: a second model names each object |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 314 fast + 10 slow, green | 275 + 7 | green |
| Last board run (date, commit, result) | none | none | green |
| Pose, 100 images, pose AP50 / AP: CPU, emulation | 0.774 / 0.428, 0.781 / 0.410 | – | near the CPU |
| Segmentation, 100 images, mIoU: CPU, emulation | 0.493, 0.473 | – | near the CPU |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |

## New decisions
- D-071 to D-077 (docs/DECISIONS.md).

## Risks and open points
- Whether two models fit into the board's accelerator memory at once is unknown → first board run.
- Depth: MiDaS is MIT, part of the family's training data is not for commercial use → owner decides.

## Next
- 10/05: find what looks different, from photos of good parts only.
- Needed from the user: the board run; the depth decision (docs/model-candidates.md).
