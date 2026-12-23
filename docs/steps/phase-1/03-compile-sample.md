# 03 — Compile the sample model

**Goal:** `gemlift compile <gemlift.yaml>` turns the sample model into accelerator artifacts on the PC.

**Needs:** 01b (container and verified files).

**To do**
- Calibration images: a `calibration_set` folder named by the manifest (at least 10 images; ask the owner which license-clean set to use).
- Preprocessing from the manifest, one implementation used for calibration and later on the board.
- Compile in the container through ONNX Runtime with the TIDL compilation provider; full log to a file, short summary on screen.
- Result says how many nodes were offloaded, how many subgraphs, what stayed on the CPU; compare with the support report.
- `slow` test: host emulation output against plain CPU output.

**Done when:** a compile of examples/yolox-nano-lite succeeds and its summary is in the handoff note.

**Out of scope:** running on the board, tuning accuracy.
