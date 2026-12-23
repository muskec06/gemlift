# gemlift progress report — 2026-12-23 — phase 2 interim

## Summary
The chain from manifest to running on the board is written: compile with real
images, deploy over SSH, run, outputs back, with a statement of where the model
ran. All of it is tested on a PC only; nothing has run on a board yet. The owner
chose to leave the board for later, so phase 2 started ahead of the gates.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 1/03b calibration images | 9144213 | 20 COCO images; emulation compared with the CPU by matching boxes |
| 2/01 SSH deploy | 1f86f80 | Verified copy to ~/.gemlift; refuses the wrong board or SDK |
| 2/02 on-board runner | c22cf91 | Placement proven from timestamps and the runtime profile |
| 2/03 run command | this push | `gemlift run` with images from the PC, outputs back |

## Measurements
PC only (host emulation, 10 of the calibration images); no accuracy meaning.

| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 159 fast + 3 slow, green | 122 + 2 | green |
| Last board run (date, commit, result) | none | none | green |
| YOLOX-nano-lite: confident CPU boxes also in emulation | 81 of 83 | – | all |
| YOLOX-nano-lite: confident emulation boxes also on the CPU | 29 of 29 | – | all |
| YOLOX-nano: lowest output correlation | 0.803 | 0.9161 (random input) | – |
| Sample model latency on accelerator | not measured | – | baseline ± tolerance |
| Sample model accuracy | not measured | – | baseline ± tolerance |

## New decisions
- D-027 to D-035 (docs/DECISIONS.md).

## Risks and open points
- Three gates (0, 1, 2) depend on one first board run; a surprise there can touch code of all three phases → run it as early as the owner can.
- YOLOX-nano's low correlation is not explained → 16-bit compile as a test; nano-lite stays the sample.
- Whether the accelerator needs root is documented by T3, not measured → 2/04 records both cases.

## Next
- 2/04 board test runs deployed models; then the gates.
- Needed from the user: the board run, when convenient.
