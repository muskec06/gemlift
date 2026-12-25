# Candidates for segmentation and pose

Looked at on 2026-12-24. The owner left the choice to the session: the two preferred ones
became `examples/yolox-pose-tiny-lite` and `examples/deeplabv3plus-mobilenetv2` (D-072). All from TI's model
zoo (11_02_00), trained on COCO, as the example YOLOX-nano-lite. License of the zoo:
BSD-3-Clause; it has no entry for these folders (`edgeai-tv`, `edgeai-mmpose`). The pose
model is made with mmpose, Apache-2.0.

Compiled with 11_00_06_00 and 20 calibration images; emulation against the plain CPU on
13 COCO images, on the PC. Nothing ran on a board.

| Model | Zoo's accuracy | On the accelerator | Emulation against the CPU |
| --- | --- | --- | --- |
| DeepLabV3+ MobileNetV2, 512, 21 classes | mIoU 57.8 | 120 of 120 nodes | 97.5 % same pixels, lowest image 85 %; person IoU 0.88 |
| LR-ASPP MobileNetV3, 512, 21 classes | mIoU 59.8 | 98 of 98 | 97.7 %, lowest 81 %; person IoU 0.85; one class lost |
| YOLOXPose-tiny-lite, 416, box step on the accelerator | AP 47.2 | 325 of 325 | 24 of 29 people; joints useless: median error 65 % of the person's height |
| The same, box step on the CPU | AP 47.2 | 216 of 325 | 28 of 29 people; joints: median error 1.5 %, 9 of 10 under 3.6 % |

- For the last row: `cpu_from` with the nodes `177`, `201`, `224`, as TI's own benchmark configuration does.
- Preferred: DeepLabV3+ and YOLOXPose with the box step on the CPU. How long that step
  takes on the board's CPU is unknown.
- Left out: models trained on ADE20K (images only for non-commercial research and
  education) and on Cityscapes (non-commercial).

## Depth, looked at on 2026-12-25

| Model in TI's zoo | License | Training data |
| --- | --- | --- |
| MiDaS small | [MIT](https://github.com/isl-org/MiDaS/blob/master/LICENSE), nothing separate said about the weights | v2.1: "10 datasets", not named for the small model. The README's list for MiDaS has [DIML](https://dimlrgbd.github.io/): "You may not use this work for commercial purposes" |
| fast-depth | Not looked at | NYU Depth V2; terms not looked at |

The owner decided on 2026-12-25 to use MiDaS with a note on its data (D-081): `examples/midas-small`.
Models trained on ADE20K or Cityscapes may now be used in the same way.
