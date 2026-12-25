# Quick start

From a clone to an installable package for the T3 Gemstone O1, with the example
model YOLOX-nano-lite. [Türkçe](../tr/quick-start.md)

> The PC steps are tested. The board steps have not been tried on a real board
> yet; see [STATUS](../STATUS.md).

## You need

- A Linux PC (x86-64) with git, [uv](https://docs.astral.sh/uv/) and Docker, and about 5 GB of free disk.
- For the last part a T3 Gemstone O1, prepared as in [board setup](../board-setup.md).

## 1. Install

```bash
git clone https://github.com/muskec06/gemlift.git && cd gemlift && uv sync
```

## 2. Download the tools and the model

```bash
uv run gemlift vendor fetch
```

```bash
uv run gemlift model fetch examples/yolox-nano-lite/gemlift.yaml
```

Every file is checked against a recorded SHA256. The tools come from Texas
Instruments, the images from COCO; both have their own licenses.

## 3. Check before compiling

```bash
uv run gemlift model support examples/yolox-nano-lite/gemlift.yaml
```

Lists operators that are expected to stay on the CPU. For this model it names 22
in the last part, which picks the boxes. The example's compile settings replace
that part as a whole, so in the end nothing stays on the CPU.

## 4. Compile

```bash
uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml
```

Takes about 4 minutes. The first line names the folder of the result,
`artifacts/yolox-nano-lite/<key>`; use it for `<key>` below.

Accuracy in emulation on the PC (about 3 minutes):

```bash
uv run gemlift accuracy examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --on emulation
```

## 5. Run on the board

`192.168.7.2` is the board's address over the USB cable. Use `--host` for another one.

Once, so that the board does not ask for your login password at every step:

```bash
ssh-copy-id gemstone@192.168.7.2
```

```bash
uv run gemlift run artifacts/yolox-nano-lite/<key> --image photo.jpg --sudo
```

The line `ran on:` must say `accelerator`. `--sudo` is there because T3
documents that only root reaches the accelerator. gemlift asks for the password
of the board's user and gives it to sudo there; it stores it nowhere.

```bash
uv run gemlift measure artifacts/yolox-nano-lite/<key> --image photo.jpg --sudo
```

## 6. Make a package

```bash
uv run gemlift package examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --version 1.0.0 --maintainer "Your Name <you@example.com>"
```

Copy the .deb from `out/` to the board. There:

```bash
sudo apt install ./gemlift-yolox-nano-lite_1.0.0_all.deb
```

```bash
sudo gemlift-yolox-nano-lite photos --draw --out result
```

`result/detections.json` lists the objects; next to it are copies of the images
with boxes. The package contains the model: check its license before you pass
the package on.

### Video and camera

The same program takes a video file or a USB camera. Both need OpenCV on the board:

```bash
sudo apt install python3-opencv
```

```bash
sudo gemlift-yolox-nano-lite street.mp4 --out result
```

```bash
sudo gemlift-yolox-nano-lite /dev/video2 --web 8080 --out result
```

`result/detections.jsonl` gets one line per frame. With `--web 8080`, open
`http://192.168.7.2:8080/` on the PC to watch; everyone who can reach the board on
the network can watch too. Ctrl+C or `--seconds 60` ends a camera. The program
skips frames of a camera that it has no time for, never those of a file. On this
board `/dev/video0` and `/dev/video1` are not cameras; plug yours in and see which
name `ls /dev/video*` adds.

#### Small objects, tracking, counting

`--tiles 2x1` cuts each image into two overlapping halves and runs the model on
both: small objects are found better, and the model takes twice as long. The
manifest's `detection.tiles: [2, 1]` makes it the default.

`--track` gives each object of a video a number that it keeps. `--count` counts
objects that cross a line (two points) or are in a zone (three or more), each
point as shares of the image, `0,0` being the upper left corner:

```bash
sudo gemlift-yolox-nano-lite street.mp4 --only person --count door=0.5,0,0.5,1 --count yard=0,0.5,1,0.5,1,1,0,1 --out result
```

An object is where the middle of its lower edge is. `result/counts.json` has the
sums: `left` and `right` (or `up` and `down`) for a line; for a zone `entered` and,
at the end, `now`. An object out of sight for more than 30 frames gets a new number
and is counted again. A camera that skips many frames loses objects sooner.
Wrong boxes are counted as well: `--min-score 0.5` starts objects only from surer ones.

`--send 192.168.7.1:9000` also sends each event, at once, as JSON over UDP to a
program on that computer. Only addresses on a local network are accepted. Nobody
confirms these packets and one can get lost; `result/detections.jsonl` has them all.
A receiver in Python:

```python
import socket

receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
receiver.bind(("", 9000))
while True:
    print(receiver.recv(2000).decode())
```

It prints, for example, `{"model": "yolox-nano-lite", "time": 1766558400.5, "area": "door", "event": "right", "class": "person", "id": 3}`.

> Video files were tried in emulation on a PC. No camera has been tried yet.

#### Joints and regions

Packages of the two other examples (section 4 of [Your own model](own-model.md)) are
used in the same way. With the pose model, `detections.json` also has the joints of
each person, and drawings and the page show them as lines; tracking and counting
work as above.

The segmentation model writes `segments.json` with the share of the image per class;
videos write `segments.jsonl`. `--draw` colors the image by class, `--maps` saves the class
number of each pixel:

```bash
sudo gemlift-deeplabv3plus-mobilenetv2 photos --draw --maps --out result
```

> Tried in emulation on the PC, not on the board.

The depth model writes `depth.json`: nearness from 0 to 1 for the image cut into three
rows and three columns; videos write `depth.jsonl`. `--draw` saves colors, `--maps` gray
images from 0 (far) to 255 (near):

```bash
sudo gemlift-midas-small photos --draw --maps --out result
```

#### What looks different

The package of `examples/mobilenet-v2-odd` learns on the board, from photos of good parts
taken with the camera and light used later: 10 or more, better 40.

```bash
sudo gemlift-mobilenet-v2-odd good-photos --learn --out known
```

```bash
sudo gemlift-mobilenet-v2-odd new-photos --good known/good.npz --out result
```

The first command also shows how odd each good photo is among the others; remove bad
photos and learn again. The second prints `good 0.71` or `odd 1.35`: above 1.00 is
beyond the limit. The second also takes a video or a camera, and `--web 8080` as above;
it writes `odd.jsonl`. What it can find and what not:
[Find what looks different](own-model.md#find-what-looks-different).

`--draw` marks the place that differs most.

The same package tells classes apart after seeing a few photos of each, in one folder per
class: 3 or more, better 10.

```bash
sudo gemlift-mobilenet-v2-odd kinds --learn-classes --out known
```

```bash
sudo gemlift-mobilenet-v2-odd new-photos --classes known/classes.npz --out result
```

The second prints the class, or `unknown` if a photo is like none of them. When this is
enough and when to train instead:
[Classes from a few photos](own-model.md#classes-from-a-few-photos).

#### Two models in a row

A second model can say more about each object the first one finds. It must be a
classification model, compiled like the first (`examples/mobilenet-v2`, or your own):

```bash
uv run gemlift package examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --then examples/mobilenet-v2/gemlift.yaml artifacts/mobilenet-v2/<key> --version 1.0.0 --maintainer "Your Name <you@example.com>"
```

```bash
sudo gemlift-yolox-nano-lite-mobilenet-v2 photos --draw --out result
```

Each object is cut out and shown to the second model: `car 0.90 (minivan 0.61)`, and
the field `then` in `detections.json`. Objects under 16 pixels are left out. The
second model always names something, also for what it never learned: `mobilenet-v2`
has no class "person". `--only car` asks only about cars.

In a video every object of every frame costs a run of the second model. With
`--track` or `--count` it is asked at the 1st, 2nd, 4th, 8th ... sight of an object,
and the class with the highest sum so far counts. How fast this is on the board
has not been measured.

#### Start with the board

A package can start its program whenever the board gets power. It is off until you say so.
Write the options into `/etc/default/gemlift-yolox-nano-lite`, for example:

```text
OPTIONS="/dev/video2 --web 8080"
```

```bash
sudo systemctl enable --now gemlift-yolox-nano-lite
```

```bash
journalctl -u gemlift-yolox-nano-lite -f
```

The last one shows what the program says. If it fails, for example because the camera is
unplugged, it starts again after 10 seconds. The results are in
`/var/lib/gemlift-yolox-nano-lite/result/`; the file starts anew at every start and after
100 MB, with one older file kept. `sudo systemctl disable --now gemlift-yolox-nano-lite` ends
it. Removing the package ends it too, and `sudo apt purge` deletes the results.

## If something fails

| Message | What to do |
| --- | --- |
| `Cannot connect to the Docker daemon` | Start Docker; your user must be allowed to use it |
| `missing or damaged; run 'gemlift model fetch' first` | Step 2 again |
| `this machine is not a known board` | `--host` points to another computer |
| `the model was made for SDK ...` | The board has another Edge AI version; compile for that one |
| `IPC init failed` | Shut the board down and take its power off; a reboot was not enough for [gemscout](../field-notes.md) after installing the Edge AI package |
| No `TIDLExecutionProvider` on the board | `pip install onnxruntime` hides the board's own version: `pip uninstall onnxruntime`, also with `sudo` |
| `ran on: cpu` | The accelerator was not used; run `python3 -m gemlift.onboard.doctor` in the clone on the board |

Next: [your own model](own-model.md).
