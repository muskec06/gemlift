# 01 — Fair and better accuracy after compiling

**Goal:** The accelerator's own box step uses the thresholds the manifest says, not those of a downloaded file.

**To do**
- TI's prototxt drops boxes under 0.3 and looks at 200 candidates; the plain model gives boxes from 0.01. Measure what this and one scale per channel do to mAP of YOLOX-nano-lite.
- Let the manifest set them; the vendor file stays as downloaded.
- Correct the numbers in the guides.

**Done when:** mAP before and after in the guides; check clean; pushed.

**Out of scope:** training.
