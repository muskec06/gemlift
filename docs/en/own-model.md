# Your own model

How to bring an ONNX model that gemlift has no example for. The worked example
is YOLOX-nano from its authors' release: `examples/yolox-nano/gemlift.yaml`.
[Türkçe](../tr/own-model.md)

> Compiling is tested on a PC. Nothing here has been tried on a real board yet;
> see [STATUS](../STATUS.md).

## Teach it your own classes

No model yet, only photos? Put them into one folder per class, 10 or more in each,
better 100, taken with the camera and light used later:

```text
photos/good/1.jpg
photos/scratch/2.jpg
```

[`training/classify.py`](../../training/classify.py) teaches MobileNet v2 these classes. It is one file and runs
without gemlift. On [Kaggle](https://www.kaggle.com/code) or
[Colab](https://colab.research.google.com/), in a notebook with a GPU and internet
switched on, with your photos uploaded:

```text
!pip install -q torch torchvision onnx onnxscript
!wget -q https://raw.githubusercontent.com/muskec06/gemlift/main/training/classify.py
!python classify.py /kaggle/input/my-photos --out trained
!zip -qr trained.zip trained
```

Download `trained.zip` and unpack it. It has the model, the class names and photos for
calibration and for the test. The model has not learned from the test photos, a fifth of all:

```bash
uv run gemlift model init trained/model.onnx --like examples/mobilenet-v2/gemlift.yaml --license Apache-2.0 --labels trained/labels.txt --labels-license Apache-2.0 --images trained/calibration --test-images trained/test --name my-classes --folder my-classes
```

`--like` takes over how photos are read and the compiler settings from the example the
training started from. `--license` is for your model: choose what you want to give it. Go on with step 2,
"See what the accelerator can take". Tried on a PC without a GPU:
four kinds of circuit board, each good or faulty, 512 photos to learn from and 128 to test
with. Right were 92.2 % on the CPU and 90.6 % compiled, in emulation; all 100 nodes can go
to the accelerator. The script also ran on Kaggle with a GPU, there with other photos.

`--no-flip` is for classes where left and right matter, such as arrows. Photos cut from
one video look alike: the test then says more than is true, so keep whole videos apart.

## Teach it your own objects

To find where things are, the photos need labels: a box around each object. Label them
with a program that writes YOLO format, one `photo.txt` for each `photo.jpg`, an empty one
if nothing is on it. 100 photos or more, with the objects as large and as many as later.

[`training/detect.py`](../../training/detect.py) teaches YOLOX-tiny these objects, starting from its authors' weights:

```text
!pip install -q torch torchvision onnx onnxscript opencv-python-headless loguru thop tqdm
!wget -q https://raw.githubusercontent.com/muskec06/gemlift/main/training/detect.py
!python detect.py /kaggle/input/my-photos --classes screw nut --out trained
!zip -qr trained.zip trained
```

`--classes` names the numbers 0, 1, 2 ... in the label files. Then, on the PC:

```bash
uv run gemlift model init trained/model.onnx --like examples/yolox-tiny/gemlift.yaml --license Apache-2.0 --labels trained/labels.txt --images trained/calibration --test-images trained/test --name my-objects --folder my-objects
```

Tried on Kaggle with a GPU, with the [BCCD](https://github.com/Shenggan/BCCD_Dataset) photos of blood cells (MIT):
291 photos to learn from, 73 to test with, three classes, 7 minutes.

| mAP@0.5 of the 73 photos | CPU | Compiled to 8 bits, emulation |
| --- | --- | --- |
| `--network tiny` (default), 60 epochs | 0.929 | 0.923 |
| `--network nano`, 25 epochs, on a PC | 0.938 | 0.784 with one scale per channel, 0.058 with one per layer |

Nano is as good before compiling, but loses much more by it; the reason is under
[Check the answers](#4-check-the-answers). The script writes two parts of the network in another form
that gives the same numbers; all 273 nodes of tiny can then go to the accelerator.

## Export from PyTorch

```python
torch.onnx.export(
    model.eval(),
    (torch.zeros(1, 3, 224, 224),),
    "model.onnx",
    input_names=["images"],
    opset_version=18,
    external_data=False,
)
```

- `opset_version=18`: the default of current versions is 20; the vendor's tools
  read up to 19.
- `external_data=False`: otherwise the weights go to a second file, and gemlift
  takes one.
- Leave out `dynamic_shapes`: the accelerator needs fixed sizes.

Tried with PyTorch 2.14. gemlift rewrites two forms this exporter uses and the
compiler does not take: the mean over height and width, and `allowzero` in
`Reshape`. The values stay the same. Before, MobileNet v3 fell into 11 parts with
the CPU in between, now into two.

| torchvision model | Nodes for the accelerator | Note |
| --- | --- | --- |
| ResNet-18 | 49 of 49 | |
| LRASPP MobileNet v3 large (segmentation) | 146 of 146 | |
| MobileNet v3 small | 121 of 122 | Useless in 8 bits (0 of 100 answers kept), 95 of 100 with `tensor_bits: 16` |

The first two had random weights, so only the offload counts.

## 1. Describe it

```bash
uv run gemlift model init model.onnx --images photos --folder my-model
```

writes `my-model/gemlift.yaml`. It reads the input and the SHA256 from the file and
asks what the file does not say: the task, the pixel values used in training and
the license. An `https://` address works too. `photos` is a folder with typical
images. The fields, to check or change:

| Field | Meaning |
| --- | --- |
| `source.url`, `sha256`, `license` | Where the model comes from. A local file works too: `file:///home/me/model.onnx`. `sha256sum model.onnx` prints the hash |
| `input` | Name, shape and type of the model's input, with batch size 1 |
| `preprocessing` | What the model was trained with: value = (pixel - mean) * scale. A wrong value costs accuracy without any error message |
| `preprocessing.antialias` | How images are made smaller. `false` for models trained with OpenCV (YOLOX, most of MMDetection), `true` (default) for torchvision and Pillow. The right one gave our three YOLOX models 0.005 to 0.012 more mAP@0.5 |
| `target.sdk` | The Edge AI version on the board, `11.0` for the current image |
| `calibration_set` | A folder with at least 10, better 20 typical images; the compiler uses them to choose its 8-bit ranges |

```bash
uv run gemlift model check examples/yolox-nano/gemlift.yaml
```

```bash
uv run gemlift model fetch examples/yolox-nano/gemlift.yaml
```

## 2. See what the accelerator can take

```bash
uv run gemlift model support examples/yolox-nano/gemlift.yaml
```

For this model it doubts two things: slices with a step of 2, and pooling with
kernels larger than 3x3. The report is an expectation, not a promise.

## 3. Compile

```bash
uv run gemlift compile examples/yolox-nano/gemlift.yaml
```

The compiler agrees with the doubts, mostly: 9 of 367 nodes stay on the CPU, 6
slices and 3 poolings, and the accelerated part splits in two. Each split costs
time, because data goes back and forth. What to do about it:

- Look for a variant of the model made for accelerators. YOLOX-nano-lite is
  one: all of its 280 nodes run on the accelerator.
- Or rewrite the layer: a 5x5 maximum pooling with step 1 gives exactly the same
  values as two of 3x3 in a row, 9x9 as four, 13x13 as six. No new training is
  needed. YOLOX-nano-lite has only 3x3 poolings, twelve of them.

## 4. Check the answers

First look at a few images yourself. `try` prints the objects or the classes by
name; `--draw` saves copies with the boxes:

```bash
uv run gemlift try examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --image photo.jpg --draw
```

It runs in emulation on this PC. `--on cpu` shows the answer without the loss
from compiling, `--on board` the board's answer.

The last lines of `compile` compare emulation with the plain CPU. For this
model the lowest correlation is 0.80 and `compile` warns. That sounds better than
it is: on 100 labelled images the model scores mAP@0.5 0.49 on the CPU and 0.008
as compiled. **This model is not usable with the default settings**; it is an example
of what to look for.

The reason is in the weights. The compiler gives each layer one 8-bit scale by
default. In the first depthwise convolution (`Conv_44`) the largest weight of a
channel is 0.03 in one and 11.4 in another, so the small channels vanish. What we
tried:

| Setting in `compile.options` | Result |
| --- | --- |
| `accuracy_level: 0` | No better |
| `advanced_options:quantization_scale_type: 4`, one scale per channel | Better, mAP@0.5 0.15; still not usable |
| `tensor_bits: 16` | mAP@0.5 0.48, nearly the CPU's 0.49 |

Often another model is the better answer. YOLOX-tiny (`examples/yolox-tiny`) has no depthwise
layers: on the same 100 COCO images mAP@0.5 is 0.567 on the CPU and 0.569 in 8 bits,
in emulation. It is about six times the work of nano; its speed on the board has not been measured.

16 bits rescue this model, but the compiler needs much longer: with the 20
calibration images it was not done when we stopped it after 18 minutes, and gemlift
stops it at 30. It finished with a folder of 4 images as `calibration_set` and

```yaml
compile:
  options:
    tensor_bits: 16
    "advanced_options:calibration_iterations": 3
```

This is not the rule for every model. For MobileNet v2, a classification model,
both settings help, and it compiles in under two minutes
(`examples/mobilenet-v2/gemlift.yaml`):

| Setting | Lowest correlation | Same best class as the CPU, 100 images |
| --- | --- | --- |
| One scale per layer | 0.76 | 48 |
| One scale per channel | 0.96 | 88 |
| `tensor_bits: 16` with one scale per layer | 0.996 | 92 |

The time 16 bits cost on the board has not been measured. For a classification
model count the answers yourself; labels are not needed:

```bash
uv run gemlift agreement artifacts/mobilenet-v2/<key> --images examples/datasets/coco-test.yaml
```

Take 100 images or more: on ten, the worst setting looked better than the second.

`tune` tries the three on your model and prints the lines for `gemlift.yaml`; allow
three times the time of `compile`. A detection model with a labelled `test_set` is
judged by its mAP:

```bash
uv run gemlift tune examples/mobilenet-v2/gemlift.yaml
```

If they do not help, take a variant trained for accelerators, here YOLOX-nano-lite:
82 of 83 confident boxes are kept.

For detection models that return boxes and labels, add the sections `detection`
and `test_set` as in `examples/yolox-nano-lite/gemlift.yaml` and measure the
accuracy on the PC, on the CPU and in emulation:

```bash
uv run gemlift accuracy examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --on cpu
```

Compare the two before you go to the board. If they differ, look at the score
threshold in the compiler's settings first: in the example it explains the whole
difference in mAP@0.5.

For a classification model, `accuracy` counts how often the right class is the
best answer (`top_1`) or among the best five (`top_5`). Give it your own photos as
`test_set`: a folder with one folder per class, named after the class, its number
in the label file (from 0) or its WordNet number:

```text
photos/tench/1.jpg
photos/tench/2.jpg
photos/207/dog.jpg
```

gemlift ships no such set: the usual one, ImageNet, may not be passed on.

For your own detection model, `test_set` can be a folder with images and labels in
YOLO format: `photo.txt` for `photo.jpg`, one line `class x y width height` per
object, as shares of the image. The two may lie side by side, in two folders, or
under `images/` and `labels/`. An image without a text file counts as empty.

### People's joints, and a class for each pixel

Two more examples work with the same commands, from `compile` to `package`:

| Example | It finds | `accuracy` prints |
| --- | --- | --- |
| `examples/yolox-pose-tiny-lite` | People and 17 joints of each | `pose_map_50`, `pose_map_50_95`: as mAP, by how near the joints are |
| `examples/deeplabv3plus-mobilenetv2` | The class of each pixel, 20 kinds of objects | `miou`: overlap with the labelled regions, mean over the classes; `pixel_accuracy` |

A pose model is a detection model with points: `task: keypoint`, and in `detection` the
`format: boxes_points`, the names of its `points` and the `lines` to draw between
them. The model's one output has a row per person: x1, y1, x2, y2, score, label, then
x, y, score per point. A segmentation model has `task: segmentation` and the section
`segmentation` with its `classes`, the background first; its one output is the class of
each pixel or a score per class.

Both on the PC, 100 images:

| Example | CPU, not compiled | Emulation |
| --- | --- | --- |
| Pose, `pose_map_50` / `pose_map_50_95` | 0.774 / 0.428 | 0.781 / 0.410 |
| Segmentation, `miou` / `pixel_accuracy` | 0.493 / 0.861 | 0.473 / 0.863 |

The model zoo states 0.578 mean IoU on its own, larger set; on 300 other images we
got 0.523. With few images a rare class weighs as much as a common one.

`accuracy` needs COCO labels for these two, as a list of images with `labels`
(`examples/datasets/coco-pose-test.yaml`); for your own images `try --draw` shows what
the model finds.

### Near and far

`examples/midas-small` shows from one camera what is near and what is far, without
meters: numbers can be compared within one image only. `try --draw` saves the image in
colors, bright is near. A model of your own needs `task: depth` and
`depth.larger: near` if larger numbers mean nearer (1 / distance), else `far`.

`accuracy` takes a folder in which each `photo.png` has a `photo_depth.npy` with the
measured distances, and if you like a `photo_depth_mask.npy` with 1 where they are
valid. [DIODE](https://diode-dataset.org/) (MIT) comes that way; 40 photos each, on the PC:

| `delta_1` / `abs_rel` | CPU, not compiled | Emulation |
| --- | --- | --- |
| Indoors | 0.857 / 0.112 | 0.853 / 0.115 |
| Outdoors | 0.593 / 0.353 | 0.585 / 0.364 |

`delta_1` is the share of pixels less than 25 % off, `abs_rel` the mean error as a share
of the distance, both after fitting scale and shift to each photo.

The model is MIT. Its authors trained it on about ten data sets, and at least one they
list (DIML) forbids commercial use. gemlift does not pass the model on, but your package
contains it: check this before you sell something with it.

### Find what looks different

`examples/mobilenet-v2-odd` needs no labels and no training: you photograph good
parts only, and it says which new photo is odd. It compares the feature maps inside
MobileNet v2, which `compile.outputs` gives out in place of the model's own answer.
Only how to use it differs from the other models: `accuracy` takes a folder with the
folder `good` (20 photos or more) and any others, such as `scratch`, as `test_set`. It
learns from every second good photo and tests with the rest.

| [VisA](https://github.com/amazon-science/spot-diff) photos, on the PC, means | `auroc` | `odd_found` | `false_alarms` |
| --- | --- | --- | --- |
| 8 products, one per photo: CPU | 0.940 | 0.82 | 0.10 |
| The same, emulation | 0.943 | 0.85 | 0.12 |
| 4 products, several loose pieces per photo: CPU | 0.784 | 0.40 | 0.08 |
| The same, emulation | 0.771 | 0.34 | 0.09 |

`auroc` is 1 if every odd photo looks odder than every good one, 0.5 for guessing. So
it helps where one part lies in the same place under the same light, and it misses
small faults on loose pieces: pcb and cashew yes, capsules and macaroni no. It is no
replacement for a check that must not miss anything. Per product: 50 good photos to
learn, 50 good and 60 faulty ones to test.

`anomaly.false_alarms: 0.1` puts the limit where a tenth of the good photos lie beyond
it; a smaller share finds fewer faults. How to use the package:
[quick start](quick-start.md), section 6.

It also marks the place that differs most, a square of about a fifth of the photo's
width. On the CPU, with 50 faulty photos of each of the 12 products, this square touched the
fault in 78 % of the photos with one part and in 54 % of those with loose pieces; a
square put anywhere by chance touches it in 13 % and 7 %.

### Classes from a few photos

The package of the same example also learns classes without training: it compares the
whole photo with the middle of each class. Measured on the CPU with VisA photos:

| Photos of each class to learn from | 9 different products | 4 circuit boards, each good or faulty: 8 classes |
| --- | --- | --- |
| 3 | 100 % right | 75 % right |
| 10 | 100 % | 85 % |
| 20 | 100 % | 87 % |

All photos of products it had not learned were called `unknown`, and under 1 % of the known
ones. So a few photos are enough for things that look different as a whole. Where a
small detail decides, train ([Teach it your own classes](#teach-it-your-own-classes)):
with 48 to 80 photos of each, that got 92 % of the same 8 classes right.

### Keep it on one page

`page` puts what is known about a compiled model into one HTML file: which layers
stay on the CPU, the newest results of `accuracy` and `measure`, the images of the
last `try`, and the settings. It says where each number was measured, and says so
if the board was not used. The file contains small copies of your images.

```bash
uv run gemlift page artifacts/yolox-nano-lite/<key>
```

## 5. Vendor settings

Options of the compiler go into the section `compile.options`, with the names of
[edgeai-tidl-tools](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_00_06_00/examples/osrt_python/README.md).
Detection models usually need their post-processing described there, otherwise
the compiler may never finish.

That description has limits of its own, and they cost us accuracy unnoticed. TI's
file for YOLOX-nano-lite drops every box under a score of 0.3 and looks at 200
candidates; the plain model gives boxes from 0.01. `detection.accelerator` in the
manifest sets both without touching the downloaded file:

```yaml
detection:
  accelerator:
    min_score: 0.01
    candidates: 1000
```

| YOLOX-nano-lite, 100 images, on the PC | mAP@0.5 | mAP@0.5:0.95 |
| --- | --- | --- |
| CPU, not compiled | 0.473 | 0.304 |
| Emulation, limits of TI's file | 0.369 | 0.224 |
| Emulation, limits as above | 0.493 | 0.283 |

With `antialias: false` as well (section 1), the CPU gives 0.485 and emulation 0.491.
More boxes to sort may cost time on the board; that has not been measured.

Does emulation tell the truth about the board? In [gemscout](../field-notes.md), a
project on the same board, mAP@0.5 was 0.5887 both on the board and in emulation.

### Leave a part on the CPU

Sometimes the accelerator's result is wrong for the last part of a model. On the pose
example everything fits the accelerator, but then the joints are off by most of the
person's height. `cpu_from` names the first nodes of such a part; they and all that
use their results stay on the CPU. `compile` counts them:

```yaml
compile:
  cpu_from: ["177", "201", "224"]
```

How long that part takes on the board's CPU has not been measured.

## Limits

- Only ONNX, one image input, batch size 1.
- `try`, `accuracy` and `package` know detection models with outputs "boxes,
  labels" (`format: boxes_labels`) or the YOLOX authors' raw output (`format:
  yolox`, see `examples/yolox-nano/gemlift.yaml`), and classification models (section `classification`, see
  `examples/mobilenet-v2/gemlift.yaml`; `model init --labels names.txt` fills it).
- Also pose models (`format: boxes_points`) and segmentation models (section
  `segmentation`), one output each, see section 4.
- `run` and `measure` work with every model; outputs come back as .npy files.

## Models we compiled

All from the ONNX model zoo, on the PC, with gemlift's defaults and three random
inputs. The numbers show that the models compile, not how accurate they are;
none has run on a board.

| Model | Nodes for the accelerator | Lowest correlation |
| --- | --- | --- |
| SqueezeNet 1.1 | 65 of 65 | 0.999 |
| ResNet-18 | 49 of 49 | 0.991 |
| ShuffleNet v2 | 174 of 174 | 0.990 |
| EfficientNet-Lite4 | 180 of 180 | 0.988 |
| Tiny YOLO v2 | 32 of 33 | 0.995 |
| UltraFace RFB-320 | 159 of 160 | 0.998 |
| Super resolution (sub-pixel CNN) | 10 of 10 | 0.998 |
| MNIST | 7 of 8 | 0.998 |

SSD-MobileNet v1 from the zoo does not compile: it contains `Loop`, and the
compiler refuses the whole model. `model support` names such nodes. Export a
detection model without its postprocessing.

`compile` prints where the tools write their messages. If it seems to hang, look
there; gemlift stops it after 30 minutes.
