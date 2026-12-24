# Replaced decisions

Moved from docs/DECISIONS.md, which holds what is in force.

| No | Date | Step | Decision | Reason |
| --- | --- | --- | --- | --- |
| D-013 | 2026-12-23 | 0/01 | Vendor downloads and `slow` tests run on the owner's PC, not in cloud sessions | software-dl.ti.com answers 403 to cloud sessions → replaced by D-020 |
| D-014 | 2026-12-23 | 0/03 | Example model is the YOLOX authors' yolox_nano.onnx (Apache-2.0), not TI's YOLOX-nano-lite | TI file could not be downloaded here to record its hash; the lite manifest is added from the owner's PC before phase 3 → replaced by D-021 |
| D-045 | 2026-12-23 | 6/01 | No BeagleY-AI profile for now; interface review and backend note only | Public sources say its images do not use the accelerator; a profile would promise what cannot run → replaced by D-048 |
