# 06 — A class for each pixel

**Goal:** A segmentation model works with the same commands as the others.

**To do**
- Example DeepLabV3+ MobileNetV2 ([candidates](../../model-candidates.md)); section `segmentation`.
- `compile` compares the classes pixel by pixel; `accuracy`: mean IoU from COCO's outlines.
- Application: share of the image per class, colored copies, class maps, video with the page.

**Done when:** accuracy on the CPU and in emulation is known; in the guides in both languages; pushed.

**Out of scope:** the user's own labelled regions; single objects apart from each other (instances).
