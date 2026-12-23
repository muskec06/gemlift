# gemlift progress report — 2026-12-23 — work without a board, interim

## Summary
The owner has no board at hand, so this period tested more on the PC. The main
finding: models with a free batch size, common in PyTorch exports, stayed on the
CPU without a word; fixed. Nothing has run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 4/01 photos | a861403 | Photos stored sideways are turned; results belong to the user, not to root |
| 0/04 emulated board test | bf7d8a8 | One command runs the on-board code with the board's real packages |
| 5/02 patches | bf7d8a8 | Upstream proposals as two patches; the owner said not to send them now |
| 2/02 free sizes, 5/01 example | 77c3779 | MobileNet v2 added as third example |
| 3/02 agreement | this push | Counts kept answers of a classification model without labels |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 211 fast + 5 slow, green | 199 + 4 | green |
| Last board run (date, commit, result) | none | none | green |
| MobileNet v2 nodes for the accelerator (PC) | 100 of 100 | 0 of 104 | all |
| MobileNet v2, best class as on the CPU (emulation, 100 images) | 81 | 42 with one scale per layer | – |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Sample model accuracy on accelerator | not measured | – | baseline ± tolerance |
| Model to on-board inference, clean start | not measured | – | < 15 min |

## New decisions
- D-050 to D-054 (docs/DECISIONS.md).

## Risks and open points
- Five phases of code wait for the first board run → that run comes before any new feature.
- 16 bits keep more answers (92 of 100) at an unknown cost in time → measure on the board.

## Next
- Gates 0/05b, 1/05, 2/05, 3/04, 4/04, 5/03, all from one or two board runs.
- Needed from the user: the board run; later a yes or no to the upstream patches; the second board.
