# 01 — Classification in the package

**Goal:** `gemlift package` builds a .deb for a classification model too.

**To do**
- Manifest section `classification`: whether the output is logits or probabilities, and a label file (URL and SHA256).
- gemlift/apps/classify.py: folder of images in, classes.json out, the best five classes with probability. Code both applications share goes into one module.
- A label file with the wrong number of lines is an error, never a wrong name.
- `model init` takes `--labels`; the MobileNet v2 example uses it.

**Done when:** the .deb of MobileNet v2 installs, runs and leaves on a clean Ubuntu 22.04 with the vendor's emulation; check clean; pushed.

**Out of scope:** camera, video.
