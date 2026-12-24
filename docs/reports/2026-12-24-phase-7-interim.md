# gemlift progress report — 2026-12-24 — phase 7 interim

## Summary
Phase 7 (wider use, needs no board) was planned and its five steps are done.
Classification models are now equal to detection models, and a model's answers can be
seen in words. Main finding: YOLOX-nano compiles in 8 bit but is useless there; 16 bit saves it.
Nothing has run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 7/01 classification package | b1ab827 | Installs, runs and leaves on a clean Ubuntu 22.04, in emulation |
| 7/02 `try` | 8ee02f1 | Objects or classes by name, on the PC or the board |
| 7/03 classification accuracy | ebacd4b | top-1 and top-5 on images sorted into folders |
| 7/04 raw YOLOX output | 628d20b | Read, scored and packaged; `tune` judges detection by mAP |
| 7/05 `page` | this push | One HTML file per compiled model |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 249 fast + 7 slow, green | 231 + 6 | green |
| Last board run (date, commit, result) | none | none | green |
| YOLOX-nano mAP@0.5: CPU / 8 bit / per channel / 16 bit | 0.489 / 0.008 / 0.151 / 0.479 | – | – |
| YOLOX-nano-lite mAP@0.5: CPU / emulation | 0.473 / 0.369 | – / 0.369 | – |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Model to on-board inference, clean start | not measured | – | < 15 min |

## New decisions
- D-059 to D-062 (docs/DECISIONS.md).

## Risks and open points
- Six phases of code wait for the first board run → that run comes before large features.
- No public labelled set for classification → the owner decides on its license.

## Next
- When results/ has a board run: the gates, phase 0 first.
- Needed from the user: the board run; choices marked "Owner" in docs/backlog.md.
