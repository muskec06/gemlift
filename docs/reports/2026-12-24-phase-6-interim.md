# gemlift progress report — 2026-12-24 — foreign models and ease of use, interim

## Summary
Models that are not ours were tried on the PC: ten from the ONNX model zoo and three
exported by PyTorch 2.14. They exposed two faults that most users would have met;
both are fixed. Two new commands replace manual work. Nothing has run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 2/02 foreign models | 8bc993a | The compiler looped forever when a part ended in a ReLU; the log can be read while it runs |
| 2/02 PyTorch exports | 5c12408 | Two forms are rewritten, wrong export settings are named |
| 0/04 own models in the emulated board test | 4052539 | Four models load in the board's own runtime, up to the missing hardware |
| 1/01 `model init`, 2/02 `tune` | this push | Manifest from an .onnx file; best of three compile settings |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 231 fast + 6 slow, green | 211 + 5 | green |
| Last board run (date, commit, result) | none | none | green |
| Foreign models that compile (PC) | 11 of 13; one refused, one not finished | – | – |
| MobileNet v3 small, parts for the accelerator | 2 | 11 | 1 |
| YOLOX-nano-lite mAP@0.5, emulation | 0.369 | 0.365 | – |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Model to on-board inference, clean start | not measured | – | < 15 min |

## New decisions
- D-055 to D-058 (docs/DECISIONS.md).

## Risks and open points
- Five phases of code wait for the first board run → that run comes before large features.
- A latency estimate without a board is not possible: the vendor's emulation reports 0 cycles.

## Next
- Without a board: docs/backlog.md, classification in `package` first.
- Needed from the user: the board run; choices marked "Owner" in docs/backlog.md.
