# 05 — People and their joints

**Goal:** A pose model works with the same commands as a detection model.

**To do**
- Example YOLOXPose-tiny-lite ([candidates](../../model-candidates.md)); its box step stays on the CPU:
  `compile.cpu_from` names nodes, all that follow them stay there too.
- `detection.format: boxes_points` with names and lines; tiles, tracking, counting and sending as before.
- `compile` compares people by their joints; `accuracy` with COCO's joint similarity.
- Drawn in `try --draw`, in the application and on its page.

**Done when:** accuracy on the CPU and in emulation is known; in the guides in both languages; pushed.

**Out of scope:** the user's own labelled joints; other sets of joints than COCO's 17 in `accuracy`.
