# gemlift progress report — 2026-12-24 — phase 8 interim

## Summary
The owner's project gemscout has run models on the same board. Phase 8 took over what it
learned (docs/field-notes.md); its four steps are done. Main finding: YOLOX-nano-lite lost
accuracy to a threshold in the vendor's file, not to the accelerator's 8 bits.
gemlift itself has not run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 8/01 equal thresholds | b4fa1ca | The manifest sets the limits of the accelerator's box step |
| 8/02 board facts | b4fa1ca | Power off after "IPC init failed", pip's ONNX Runtime, in the guides |
| 8/03 YOLO labels | e335984 | Own labelled folders; images made smaller as OpenCV does |
| 8/04 video and camera | this push | Video tried on a clean Ubuntu 22.04; camera waits for the board |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 253 fast + 7 slow, green | 249 + 7 | green |
| Last board run (date, commit, result) | none | none | green |
| YOLOX-nano-lite mAP@0.5, on the PC: CPU / emulation | 0.485 / 0.491 | 0.473 / 0.369 | – |
| gemscout's 640 model, CPU: gemlift / gemscout | 0.4362 / 0.4367 | – | equal |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Model to on-board inference, clean start | not measured | – | < 15 min |

## New decisions
- D-063 to D-067 (docs/DECISIONS.md).

## Risks and open points
- More boxes per image may cost time on the board → `measure` shows it on the first run.
- Camera path untested → first try on the board, with `--seconds 60`.

## Next
- When results/ has a board run: the gates, phase 0 first.
- Needed from the user: the board run; choices marked "Owner" in docs/backlog.md.
