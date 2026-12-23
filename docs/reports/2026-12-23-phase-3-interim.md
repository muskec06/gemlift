# gemlift progress report — 2026-12-23 — phase 3 interim

## Summary
Latency, accuracy and baseline comparison are written and tested on a PC. The
first real accuracy numbers exist, from CPU and host emulation. They show that
the detection threshold in the model zoo's settings, not 8-bit quantization,
lowers mAP@0.5. Nothing has run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 2/04 board test runs models | 1b7e833 | One board run answers three gates and the root question |
| 3/01 latency | 2db41b5 | Timed runs apart from the profiled proof run |
| 3/02 labelled set | this push | mAP on 100 COCO images, checked against pycocotools |
| 3/03 baseline | this push | `gemlift compare`, exit code 1 when worse |

## Measurements
PC, YOLOX-nano-lite, 100 images of COCO val2017.

| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 179 fast + 3 slow, green | 159 + 3 | green |
| Last board run (date, commit, result) | none | none | green |
| mAP@0.5, CPU, all boxes | 0.473 | – | – |
| mAP@0.5, CPU, boxes from score 0.3 | 0.365 | – | – |
| mAP@0.5, emulation (threshold 0.3 built in) | 0.365 | – | – |
| mAP@0.5:0.95, CPU from score 0.3 / emulation | 0.246 / 0.223 | – | – |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Sample model accuracy on accelerator | not measured | – | baseline ± tolerance |

## New decisions
- D-036 to D-040 (docs/DECISIONS.md).

## Risks and open points
- Code of phases 0 to 3 is untested on the board → the board run is now the most useful next action.
- Score threshold 0.3 → owner decides whether a lower one is worth trying.

## Next
- Gates 0/05b, 1/05, 2/05, 3/04 after the board run; phase 4 (package).
- Needed from the user: the board run; which application the .deb of phase 4 contains.
