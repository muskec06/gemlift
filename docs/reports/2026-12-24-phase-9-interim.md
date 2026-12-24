# gemlift progress report — 2026-12-24 — phase 9 interim

## Summary
Phase 9 (small and moving objects) is done, on the PC. Tiles, tracking and counting came from
gemscout, whose results on the same model and images gemlift now reproduces.
Nothing of gemlift has run on a board yet.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 9/01 tiles | 3abacd5 | `--tiles 2x1`, an object on the seam counts once |
| 9/02 tracking | 3abacd5 | Objects in a video keep their number |
| 9/03 counting | 3abacd5 | Over a line or in a zone, in counts.json and on the page |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 275 fast + 7 slow, green | 253 + 7 | green |
| Last board run (date, commit, result) | none | none | green |
| gemscout's 640 model, CPU, mAP@0.5: whole / two tiles | 0.436 / 0.583 | 0.436 / – | gemscout: 0.437 / 0.583 |
| The same, two tiles, emulation | 0.5863 | – | gemscout on the board: 0.5897 |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Model to on-board inference, clean start | not measured | – | < 15 min |

## New decisions
- D-068 to D-070 (docs/DECISIONS.md).

## Risks and open points
- Wrong boxes are counted too → `--min-score 0.5`; on a made-up video chairs fell from 8 to 4 of about 5.
- Speed of tracking and joining on the board's processor is unknown → first board run.

## Next
- When results/ has a board run: the gates, phase 0 first.
- Needed from the user: the board run; choices marked "Owner" in docs/backlog.md.
