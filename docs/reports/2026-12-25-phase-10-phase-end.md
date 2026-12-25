# gemlift progress report — 2026-12-25 — phase 10 phase end

## Summary
Phase 10 (new kinds of work) is done, on the PC. gemlift now knows six kinds of answers: objects,
joints, classes, regions, depth and oddness. The last two were each added as one task module.
Nothing of gemlift has run on a board yet.

## Finished steps (since the interim report of the same day)
| Step | Commit | One sentence |
| --- | --- | --- |
| 10/05 odd ones | e87aa3e | Says which photo looks different from good ones, without training |
| 10/03 depth | d402f87 | Near and far from one camera, with MiDaS small |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 333 fast + 12 slow, green | 314 + 10 | green |
| Last board run (date, commit, result) | none | none | green |
| Odd ones, 8 products with one part per photo, AUROC: CPU, emulation | 0.908, 0.914 | – | near the CPU |
| The same, 4 products with loose pieces | 0.732, 0.710 | – | near the CPU |
| Depth, 40 photos indoors, delta_1: CPU, emulation | 0.857, 0.853 | – | near the CPU |
| Depth, 40 photos outdoors | 0.593, 0.585 | – | near the CPU |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |

## New decisions
- D-078 to D-082 (docs/DECISIONS.md).

## Risks and open points
- All of this is emulation; speed and accelerator use are unknown → first board run.
- MiDaS: at least one data set of its family is not for commercial use → said in manifest and guides.
- Odd ones: misses small faults on loose pieces → said in the guides.

## Next
- When results/ has a board run: the gates, phase 0 first.
- Needed from the user: the board run; choices marked "Owner" in docs/backlog.md.
