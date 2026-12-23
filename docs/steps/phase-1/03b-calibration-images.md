# 03b — Compile the sample model with real calibration images

(03a built the compile command and proved it with random calibration input.)

**Goal:** `gemlift compile <gemlift.yaml>` turns the sample model into accelerator artifacts on the PC.

**Needs:** the owner's answers: which calibration images, and which image library (Pillow's license, MIT-CMU, is not on the allowed list of CLAUDE.md).

**To do**
- Calibration images: a `calibration_set` folder named by the manifest (at least 10 images; ask the owner which license-clean set to use).
- Preprocessing from the manifest, one implementation used for calibration and later on the board.
- Vendor options for the sample (TI's zoo offloads the post-processing with a separate prototxt and 16-bit layers): a `compile` section in the manifest.
- `slow` test: host emulation output against plain CPU output.

**Done when:** a compile of examples/yolox-nano-lite succeeds and its summary is in the handoff note.

**Out of scope:** running on the board, tuning accuracy.
