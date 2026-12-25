# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Teach YOLOX your own objects from photos with labels in YOLO format.

Runs by itself, without gemlift: on Kaggle, Colab or your computer; a GPU makes
it many times faster. Needs git and:
pip install torch torchvision onnx onnxscript opencv-python-headless loguru thop tqdm

    python detect.py photos --classes screw nut --out trained

Each photo.jpg has a photo.txt beside it, or in labels/ where the photo is in
images/: one line per object, "class x y width height", as parts of the photo's
size. The network and its first weights are the YOLOX authors' (Apache-2.0),
fetched at a fixed version. See "Teach it your own objects" in docs/en/own-model.md.
"""

import argparse
import hashlib
import json
import math
import random
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any, NamedTuple

YOLOX = "https://github.com/Megvii-BaseDetection/YOLOX"
COMMIT = "419778480ab6ec0590e5d3831b3afb3b46ab2aa3"  # 0.3.0
WEIGHTS = f"{YOLOX}/releases/download/0.1.1rc0"


class Network(NamedTuple):
    width: float
    depthwise: bool
    file: str
    sha256: str


NETWORKS = {
    "tiny": Network(0.375, False, "yolox_tiny.pth", "9de513de589ac98bb92d3bca53b5af7b9acfa9b0bacb831f7999d0f7afaee8f0"),
    "nano": Network(0.25, True, "yolox_nano.pth", "cd28f55fbbc1829f99d9ac9b38a16d259a22889739c8728ea877610201feff7b"),
}
"""Nano is the smaller one, but loses much more when compiled to 8 bits: its depthwise layers are the reason."""
SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp"}
SIZE = 416
GREY = 114
FEWEST = 20
CALIBRATION = 40
Box = tuple[int, float, float, float, float]
"""Class, center x, center y, width, height; the last four from 0 to 1."""


def label_file(photo: Path) -> Path:
    """photo.txt beside the photo, or under labels/ where the photo is under images/."""
    beside = photo.with_suffix(".txt")
    parts = list(photo.parent.parts)
    if beside.is_file() or "images" not in parts:
        return beside
    parts[len(parts) - 1 - parts[::-1].index("images")] = "labels"
    return Path(*parts) / beside.name


def read_boxes(file: Path, classes: int) -> list[Box]:
    boxes: list[Box] = []
    for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            label, x, y, width, height = line.split()
            box = (int(label), float(x), float(y), float(width), float(height))
        except ValueError:
            raise SystemExit(f"error: {file}:{number}: not 'class x y width height'") from None
        if not 0 <= box[0] < classes:
            raise SystemExit(f"error: {file}:{number}: class {box[0]}, but --classes names 0 to {classes - 1}")
        if not all(0 <= value <= 1 for value in box[1:]) or 0 in box[3:]:
            raise SystemExit(f"error: {file}:{number}: the box must be in parts of the photo's size, 0 to 1")
        boxes.append(box)
    return boxes


def find_photos(source: Path, classes: int) -> dict[Path, list[Box]]:
    """Photo -> its objects. The same photo twice counts once; a photo without a label file is an error."""
    photos: dict[Path, list[Box]] = {}
    seen: set[str] = set()
    for photo in sorted(path for path in source.rglob("*") if path.suffix.lower() in SUFFIXES):
        content = hashlib.sha256(photo.read_bytes()).hexdigest()
        if content in seen:
            continue
        seen.add(content)
        file = label_file(photo)
        if not file.is_file():
            raise SystemExit(f"error: {photo}: no label file {file}; make an empty one if nothing is in the photo")
        photos[photo] = read_boxes(file, classes)
    if len(photos) < FEWEST:
        raise SystemExit(f"error: {source}: {len(photos)} photos, needs {FEWEST}; 100 or more are better")
    return photos


def split(photos: dict[Path, list[Box]], share: float) -> tuple[list[Path], list[Path]]:
    """(to learn from, to test with), always the same for the same photos."""
    mixed = random.Random(0).sample(sorted(photos), len(photos))
    count = max(1, round(len(photos) * share))
    return sorted(mixed[count:]), sorted(mixed[:count])


def fetch(folder: Path, network: Network) -> Path:
    """The authors' code and weights, checked; kept in `folder` for the next run. Returns the weights."""
    code, weights = folder / "YOLOX", folder / network.file
    if not code.exists():
        subprocess.run(["git", "clone", "--quiet", YOLOX, str(code)], check=True)
    subprocess.run(["git", "-C", str(code), "checkout", "--quiet", COMMIT], check=True)
    if not weights.exists():
        urllib.request.urlretrieve(f"{WEIGHTS}/{network.file}", weights)
    if hashlib.sha256(weights.read_bytes()).hexdigest() != network.sha256:
        raise SystemExit(f"error: {weights}: not the expected file; delete it and try again")
    sys.path.insert(0, str(code))
    return weights


def build(classes: int, network: Network, weights: Path) -> Any:
    """The network with new last layers; everything else starts from the authors' weights (COCO)."""
    import torch
    from yolox.models import YOLOPAFPN, YOLOX, YOLOXHead  # pyright: ignore

    sizes = [256, 512, 1024]
    model = YOLOX(
        YOLOPAFPN(0.33, network.width, in_channels=sizes, depthwise=network.depthwise),
        YOLOXHead(classes, network.width, in_channels=sizes, depthwise=network.depthwise),
    )
    for part in model.modules():
        if isinstance(part, torch.nn.BatchNorm2d):
            part.eps, part.momentum = 1e-3, 0.03
    model.head.initialize_biases(1e-2)
    known = torch.load(weights, map_location="cpu", weights_only=True)["model"]
    model.load_state_dict({name: value for name, value in known.items() if "cls_preds" not in name}, strict=False)
    model.head.use_l1 = True
    return model


def place(picture: Any, boxes: list[Box], vary: bool, flip: bool) -> tuple[Any, Any]:
    """The photo on a grey square, and its objects there in pixels: [class, x, y, width, height].

    Without `vary` as gemlift prepares photos: as large as fits, in the upper left corner.
    """
    import cv2
    import numpy as np

    height, width = picture.shape[:2]
    scale, left, top = min(SIZE / height, SIZE / width), 0.0, 0.0
    if vary:
        scale *= random.uniform(0.6, 1.5)
        left, top = ((SIZE - side * scale) * random.random() for side in (width, height))
        color = cv2.cvtColor(picture, cv2.COLOR_BGR2HSV).astype(np.float32)
        color *= np.array([1, random.uniform(0.7, 1.3), random.uniform(0.7, 1.3)], np.float32)
        picture = cv2.cvtColor(np.clip(color, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
    if scale < 1:  # warpAffine alone would leave out pixels
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        picture = cv2.resize(picture, size, interpolation=cv2.INTER_LINEAR)
        move = np.array([[1, 0, left], [0, 1, top]], np.float32)
    else:
        move = np.array([[scale, 0, left], [0, scale, top]], np.float32)
    canvas = cv2.warpAffine(picture, move, (SIZE, SIZE), borderValue=(GREY, GREY, GREY))
    objects: list[list[float]] = []
    for label, x, y, wide, high in boxes:
        start = [(x - wide / 2) * width * scale + left, (y - high / 2) * height * scale + top]
        end = [start[0] + wide * width * scale, start[1] + high * height * scale]
        x1, y1, x2, y2 = (min(max(value, 0), SIZE) for value in (*start, *end))
        whole = (end[0] - start[0]) * (end[1] - start[1])
        if min(x2 - x1, y2 - y1) > 2 and (x2 - x1) * (y2 - y1) > 0.3 * whole:  # else hardly in the picture
            objects.append([label, (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1])
    if vary and flip and random.random() < 0.5:
        canvas = canvas[:, ::-1]
        objects = [[label, SIZE - x, y, wide, high] for label, x, y, wide, high in objects]
    return np.ascontiguousarray(canvas.transpose(2, 0, 1), np.float32), objects


def train(photos: dict[Path, list[Box]], learn: list[Path], options: argparse.Namespace, weights: Path) -> Any:
    """The moving average of the weights, as the authors keep it; test photos are not looked at."""
    import cv2
    import torch

    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    most = max(1, max(len(photos[photo]) for photo in learn))

    class Photos(torch.utils.data.Dataset[Any]):
        def __len__(self) -> int:
            return len(learn)

        def __getitem__(self, index: int) -> tuple[Any, Any]:
            random.seed(int(torch.randint(1 << 30, (1,))))
            picture = cv2.imread(str(learn[index]))
            if picture is None:
                raise ValueError(f"{learn[index]}: not a photo")
            pixels, objects = place(picture, photos[learn[index]], True, not options.no_flip)
            targets = torch.zeros(most, 5)
            if objects:
                targets[: len(objects)] = torch.tensor(objects)
            return torch.from_numpy(pixels), targets

    batch = min(16, len(learn))
    data = torch.utils.data.DataLoader(Photos(), batch, True, num_workers=options.workers, drop_last=True)
    model = build(len(options.classes), NETWORKS[options.network], weights).to(device).train()
    total = options.epochs * len(data)
    average = torch.optim.swa_utils.AveragedModel(
        model, avg_fn=lambda old, new, count: old + (new - old) * max(0.002, 1 / (1 + float(count))), use_buffers=True
    )
    decayed = [value for value in model.parameters() if value.ndim > 1]
    others = [value for value in model.parameters() if value.ndim <= 1]
    steps = torch.optim.SGD(
        [{"params": decayed, "weight_decay": 5e-4}, {"params": others}],
        lr=0.01 * batch / 16,
        momentum=0.9,
        nesterov=True,
    )
    warm = max(1, min(total // 5, 3 * len(data)))

    def pace(step: int) -> float:
        if step < warm:
            return ((step + 1) / warm) ** 2
        return 0.05 + 0.475 * (1 + math.cos(math.pi * (step - warm) / max(1, total - warm)))

    schedule = torch.optim.lr_scheduler.LambdaLR(steps, pace)
    for epoch in range(1, options.epochs + 1):
        lost = 0.0
        for pictures, targets in data:
            steps.zero_grad()
            loss = model(pictures.to(device), targets.to(device))["total_loss"]
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 35)
            steps.step()
            schedule.step()
            average.update_parameters(model)
            lost += loss.item() / len(data)
        print(f"epoch {epoch} of {options.epochs} on {device}: loss {lost:.2f}", flush=True)
    return average.module.cpu().eval()


def for_the_board(model: Any) -> None:
    """The same calculation in forms that TI's compiler gives to the accelerator."""
    import torch

    # Every second pixel four times, then a 3x3 convolution: is one 6x6 convolution with step 2.
    stem = model.backbone.backbone.stem
    old = stem.conv.conv
    new = torch.nn.Conv2d(3, old.out_channels, 6, 2, 2, bias=False)
    with torch.no_grad():
        for part, (down, right) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            new.weight[:, :, down::2, right::2] = old.weight[:, 3 * part : 3 * part + 3]
    model.backbone.backbone.stem = torch.nn.Sequential(new, stem.conv.bn, stem.conv.act)
    # The largest of 5x5, 9x9 or 13x13: is that of 3x3, two, four or six times in a row.
    for part in list(model.modules()):
        for name, layer in list(part.named_children()):
            if isinstance(layer, torch.nn.ModuleList) and all(isinstance(pool, torch.nn.MaxPool2d) for pool in layer):
                rows = [[torch.nn.MaxPool2d(3, 1, 1)] * (pool.kernel_size // 2) for pool in layer]
                setattr(part, name, torch.nn.ModuleList(torch.nn.Sequential(*row) for row in rows))


def save(model: Any, photos: dict[Path, list[Box]], learn: list[Path], test: list[Path], out: Path) -> None:
    import torch

    model.head.decode_in_inference = False  # gemlift reads the network's own numbers
    for_the_board(model)
    torch.onnx.export(
        model,
        (torch.zeros(1, 3, SIZE, SIZE),),
        str(out / "model.onnx"),
        input_names=["images"],
        output_names=["output"],
        opset_version=18,
        dynamo=True,
        external_data=False,
    )
    copy(test, out / "test", photos)
    share = min(CALIBRATION, len(learn))
    copy([learn[index * len(learn) // share] for index in range(share)], out / "calibration", None)


def copy(paths: list[Path], folder: Path, photos: "dict[Path, list[Box]] | None") -> None:
    """With `photos` the labels too."""
    folder.mkdir()
    for number, photo in enumerate(paths):
        shutil.copyfile(photo, folder / f"{number:04}{photo.suffix.lower()}")
        if photos is not None:
            lines = "".join(" ".join(map(str, box)) + "\n" for box in photos[photo])
            (folder / f"{number:04}.txt").write_text(lines, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Teach YOLOX your own objects.")
    parser.add_argument("photos", type=Path, help="folder with photos and their labels in YOLO format")
    parser.add_argument("--classes", nargs="+", required=True, help="names of classes 0, 1, 2 ... in the label files")
    parser.add_argument("--out", type=Path, default=Path("trained"), help="new folder (default: %(default)s)")
    parser.add_argument("--network", choices=list(NETWORKS), default="tiny", help="default: %(default)s")
    parser.add_argument("--epochs", type=int, default=60, help="times each photo is seen (default: %(default)s)")
    parser.add_argument("--test-share", type=float, default=0.2, help="photos kept for the test (default: %(default)s)")
    parser.add_argument("--no-flip", action="store_true", help="if left and right matter, as with arrows or text")
    parser.add_argument("--workers", type=int, default=2, help="processes that read photos (default: %(default)s)")
    parser.add_argument("--downloads", type=Path, default=Path("yolox-download"), help="default: %(default)s")
    options = parser.parse_args()
    if options.out.exists():
        raise SystemExit(f"error: {options.out} exists; choose another folder with --out")
    photos = find_photos(options.photos, len(options.classes))
    learn, test = split(photos, options.test_share)
    counts = {
        name: [sum(box[0] == label for path in paths for box in photos[path]) for paths in (learn, test)]
        for label, name in enumerate(options.classes)
    }
    print(f"{len(learn)} photos to learn from, {len(test)} to test with")
    print(", ".join(f"{name}: {a} + {b}" for name, (a, b) in counts.items()), "objects")
    if missing := [name for name, (known, _) in counts.items() if not known]:
        raise SystemExit(f"error: no object to learn from: {', '.join(missing)}")
    options.downloads.mkdir(parents=True, exist_ok=True)
    model = train(photos, learn, options, fetch(options.downloads, NETWORKS[options.network]))
    options.out.mkdir(parents=True)
    save(model, photos, learn, test, options.out)
    (options.out / "labels.txt").write_text("".join(f"{name}\n" for name in options.classes), encoding="utf-8")
    about = {"photos_learned_and_tested": [len(learn), len(test)], "objects": counts, "network": options.network}
    about["epochs"] = options.epochs
    (options.out / "training.json").write_text(json.dumps(about, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"written: {options.out}")


if __name__ == "__main__":
    main()
