# 04 — Raw YOLOX output

**Goal:** Detection models with the YOLOX authors' output [1, n, 5 + classes] can be tried, scored and packaged.

**To do**
- New `detection.format`; decoding with numpy, checked against the CPU result of a known image.
- Same non-maximum suppression as for `boxes_labels`.

**Done when:** YOLOX-nano on the CPU finds the objects of a test image; pushed.

**Out of scope:** formats of models under AGPL as examples.
