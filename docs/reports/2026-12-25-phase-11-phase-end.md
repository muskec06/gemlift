# gemlift progress report — 2026-12-25 — phase 11 phase end

## Summary
Phase 11 (from your own photos) is done, on the PC. A user can now train classes or objects with one
file, learn from a few photos on the board, see where a photo looks odd, and start with the board.
Nothing of gemlift has run on a board yet.

## Finished steps
| Step | Commit | One sentence |
| --- | --- | --- |
| 11/01 train classes, 11/06 few photos | 8bee6f8 | Training script, `model init --like`, classes without training |
| 11/02 train objects | this commit | YOLOX-tiny from photos with YOLO labels; ran on a Kaggle GPU |
| 11/03 fault place | b90daa8 | Finds more faults and marks the place |
| 11/04 camera, 11/05 service | 395ef31 | Video for every application; systemd service, off by default |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 350 fast + 12 slow, green | 333 + 12 | green |
| Last board run (date, commit, result) | none | none | green |
| Odd ones, 8 products with one part per photo, AUROC, emulation | 0.943 | 0.914 | better |
| The same, 4 products with loose pieces | 0.771 | 0.710 | better |
| Trained classes, 8 of circuit boards: CPU, emulation | 0.922, 0.906 | – | near the CPU |
| Trained objects, blood cells, mAP@0.5: CPU, emulation | 0.929, 0.923 | – | near the CPU |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |

## New decisions
- D-083 to D-089 (docs/DECISIONS.md).

## Risks and open points
- All of this is emulation or CPU of a PC; speed on the board is unknown → first board run.
- The training scripts ran on this PC and on Kaggle, not on Colab. The nano network loses much in 8 bits (0.938 to 0.784).

## Next
- When results/ has a board run: the gates, phase 0 first.
- Needed from the user: the board run.
