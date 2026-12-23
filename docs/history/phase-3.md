# Phase 3 — older handoff notes

### phase-3/02-labelled-set and 03-baseline — done (this commit)
- What exists: gemlift/accuracy.py (`evaluate`, `read_coco`, `read_boxes_labels`), scoring.py (`load_test`, `run_on_pc`, `score_outputs`), baseline.py (`compare`, `write_baseline`), backends/tidl/predict.py, manifest section `detection`, CLI `accuracy` and `compare`.
- Next step will use: `gemlift compare <measurements.json> <baseline.yaml> --create`.
- Run: `uv run gemlift accuracy examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --on emulation`
- Result (PC, 100 images, mAP@0.5 / 0.5:0.95): CPU 0.473 / 0.304; CPU without boxes under score 0.3: 0.365 / 0.246; emulation 0.365 / 0.223.
- Decision: D-038 to D-040.
- Open/problem: the zoo's prototxt drops boxes scored under 0.3; that, not quantization, explains the lower mAP@0.5. A lower threshold is a manifest change for the owner to weigh (more boxes, maybe slower).

