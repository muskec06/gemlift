# 03 — `gemlift run` from the PC

**Goal:** `gemlift run <artifact folder> --host <board> --image a.jpg` runs a deployed model on the board and brings the outputs back.

**To do**
- Images are preprocessed on the PC with gemlift/preprocess.py and sent as .npy files; random input without `--image`.
- Outputs, the runner's record and its log come back to `out/`.
- `--sudo` for boards whose accelerator only root can reach.

**Done when:** check clean; pushed.

**Out of scope:** drawing boxes, accuracy.
