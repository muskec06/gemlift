# 02 — Accuracy against a labelled set

**Goal:** mAP@0.5 of a detection model on a fixed set of images the compiler has not seen.

**To do**
- Test set as a YAML list like the calibration set, plus the labels file, downloaded with SHA256, never committed. No image of the calibration set in it.
- The manifest says how to read the model's outputs (boxes and labels first; raw YOLOX output later if needed).
- Boxes back to image coordinates with the same letterbox rule as preprocessing.py.
- Own mAP implementation, checked once against pycocotools on a PC.
- Accuracy from PC runs (plain CPU, emulation) is labelled as such.

**Done when:** check clean; numbers of yolox-nano-lite on CPU and in emulation in the handoff note; pushed.

**Out of scope:** tuning, other tasks than detection.
