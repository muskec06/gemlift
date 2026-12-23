# 03a — Compile command

**Goal:** `gemlift compile <gemlift.yaml>` turns a fetched model into accelerator artifacts on the PC.

**To do**
- Worker command in the container: infer shapes, compile through ONNX Runtime with the TIDL compilation provider, then run once in host emulation and once on the plain CPU provider.
- Calibration input for now: `--random-calibration N`, explicit and recorded; such artifacts are marked as not usable for accuracy.
- Output in artifacts/<name>/<key>/ (04); same inputs give "already compiled"; full log next to the artifact folder.
- Summary: nodes offloaded, subgraphs, what stayed on the CPU against the support report, emulation against CPU output.
- `slow` test with a small model.

**Done when:** both examples compile in the container; pushed.

**Out of scope:** images, accuracy, the board.
