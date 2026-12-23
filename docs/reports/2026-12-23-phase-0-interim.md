# gemlift progress report — 2026-12-23 — phase 0 interim

## Summary
The survey, board profile, model manifest and board test loop are in place.
Phase 0 now waits for its first run on the real board. Main finding: the
project's reason stands while the board is on SDK 11.0, because TI's own
command line tool (TIDLRunner) starts at 11.1.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 0/01 ecosystem survey | 16ba620 | What exists in t3gemstone and at TI, and what is left for gemlift |
| 0/02 board profile | 430bd4a | Typed profile, loader, `gemlift board` |
| 0/03 model manifest | ac2d885 | `gemlift model check` and verified `fetch`, YOLOX-nano example |
| 0/04 board test loop | 93225e3 | Doctor and one-command board run; awaiting board |
| 0/05a phase 1 step files | this push | Phase 1 can start where it does not need the board |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 55, green | 2 | green |
| Last board run (date, commit, result) | none | none | green |
| Image / SDK version on the board | documented, not measured | – | recorded |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Sample model accuracy | not measured | – | baseline ± tolerance |
| Model to on-board inference, clean start | not measured | – | < 15 min |

## New decisions
- D-012 to D-016 (docs/DECISIONS.md).

## Risks and open points
- TI's download server refuses cloud sessions → vendor steps run on the owner's PC.
- TIDLRunner covers much of phases 1 and 3 from SDK 11.1 on → review the plan when the board image moves.
- The 10.4 ms / 0.3749 baseline used a 67-image set that is not identified → owner asks the T3 team before phase 3.

## Next
- 1/02 support report, 1/01a vendor pinning, 1/04 artifact layout (no board needed).
- Needed from the user: docs/board-setup.md once, then `git pull && bash scripts/board-test.sh --push` on the board.
