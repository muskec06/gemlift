# gemlift progress report — 2026-12-23 — phases 4 to 6 interim

## Summary
A compiled model becomes one .deb with an application that finds objects in
images; it installs, runs and leaves cleanly on a fresh Ubuntu 22.04, in PC
emulation. Guides exist in English and Turkish. Everything that needs no board
and no owner decision is done; nothing has run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 4/01 to 4/03 application, .deb, clean install | 5dd95ca | Two faults with Ubuntu's Pillow 9.0.1 found and fixed before the board |
| 5/01 guides | this push | Quick start, own model, board setup; commands checked by a test |
| 5/02 upstream proposals | this push | Five proposals written, none sent |
| 6/01 interface review | this push | Gaps for a second board; no BeagleY-AI profile (D-045) |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 199 fast + 4 slow, green | 179 + 3 | green |
| Last board run (date, commit, result) | none | none | green |
| Fresh clone to .deb on the PC | about 3.5 min (container image already built) | – | – |
| Size of the .deb | 10.1 MB | – | – |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Sample model accuracy on accelerator | not measured | – | baseline ± tolerance |
| Model to on-board inference, clean start | not measured | – | < 15 min |

## New decisions
- D-041 to D-046 (docs/DECISIONS.md).

## Risks and open points
- Five phases of code wait for the first board run → that run comes before any new feature.
- Runtime, versions and paths fit T3's real packages in an arm64 emulation (added later); the accelerator itself is untested.
- YOLOX-nano is unusable in 8 bit (0 of 307 confident places survive); cause found, no fix. YOLOX-nano-lite is not affected.

## Next
- Gates 0/05b, 1/05, 2/05, 3/04, 4/04, 5/03, all from one or two board runs.
- Needed from the user: the board run; approval of docs/upstream.md; the second board.
