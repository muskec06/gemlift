# What gemscout measured on the board

[gemscout](https://github.com/muskec06/gemscout) is the owner's entry for the T3
Gemstone Challenge: detection of vehicles and people from the air. It uses the same
board, vendor release (11_00_06_00) and package (`t3-gem-o1-edgeai` 11.0-3) as
gemlift. The numbers below are its records of 2026-12-19, at commit 8b4a034, in
`takimlar/gemscout/docs/kart-olcum/` and `README.md`.

**They are not gemlift runs.** gemlift's code has not run on a board; the gates in
docs/STATUS.md stay open until results/ holds a run (D-005, D-063).

| Seen on the board | What it means for gemlift |
| --- | --- |
| Artifacts compiled on a PC with 11_00_06_00 run on the accelerator; whole model in one part | The chosen release and flow are right |
| mAP@0.5 on 193 images: board 0.5887, emulation on the PC 0.5887; AP per class, precision and recall agree too | `accuracy --on emulation` predicts the board's accuracy, for this model at least |
| One call of YOLOX-tiny-lite: 640 input about 30 ms, 416 input about 18 ms; 53 times and 39 times faster than the board's CPU (two calls per image: 59.4 and 35.2 ms, 3143 and 1362 ms) | Order of size to expect; not a promise for other models |
| Pre- and postprocessing in Python on the A53 cores took more time than the model: 5.4 images per second end to end, 14.8 after moving the stages to threads | An application needs threads, `measure` shows the model only |
| "IPC init failed" after the first installation of the Edge AI package; a reboot did not help, taking the power off did | Say so in the guides and in the error |
| The accelerator needs root and `/opt/t3-edgeai-env` | As gemlift assumes |
| `pip install onnxruntime` hides the board's own ONNX Runtime with TIDL | Say so in the guides |
| USB camera: needs `kernel-module-uvcvideo-<kernel>`; `/dev/video0` and `1` are the video codec; one driver buffer halves the rate of a Logitech C270, two do not | For the camera application |
| 10 minutes without a break: speed stays, 80 to 85 °C | – |

gemlift's `accuracy` was checked against these records: gemscout's 640 model on whole
images, on the PC's CPU, gives mAP@0.5 0.4362; gemscout wrote down 0.4367, and with
its own resizing gemlift gives 0.4366.

Cut into two tiles (`--tiles 2x1`), as gemscout does, the same model gives mAP@0.5 0.5826 on the
CPU: gemscout wrote down 0.5826. COCO's limit of 100 boxes per image had to go for this, 24 of the
193 images show more objects; `accuracy` now raises it where labels need that.

The compiled files gemscout ran on the board also run in gemlift's emulation: whole images,
gemlift's default resizing, mAP@0.5 0.4434 against 0.4267 on the CPU. gemscout's board value of
0.5887 cannot be compared with these, there each image was cut into two parts.

With two tiles gemlift's emulation gives 0.5863; the board gave gemscout 0.5897 with the same compiled
files, images and way of joining. The cause of the 0.003 was not looked for; the two read and shrink
images with different libraries.

The image was Desktop v2026.3 on an SD card, not the Minimal v2026.1 reference image.
