# 01 — Detection application

**Goal:** a small application that finds objects in a folder of images on the board, without a PC.

**To do**
- gemlift/apps/detect.py: folder of images in, detections.json out, boxes drawn into copies on request. It says where the model ran, with the same proof as the runner.
- Same preprocessing and box reading as on the PC; both must work with the numpy and Pillow of Ubuntu 22.04.
- Class names in the manifest.

**Done when:** check clean; pushed.

**Out of scope:** camera, video, live display (owner may choose it later, D-041).
