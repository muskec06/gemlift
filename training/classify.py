# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Teach MobileNet v2 your own classes from a folder with one folder per class.

Runs by itself, without gemlift: on Kaggle, Colab or your computer, faster with
a GPU. Needs: pip install torch torchvision onnx onnxscript

    python classify.py photos --out trained

`trained` then has model.onnx, labels.txt, and the photos the model did not
learn from: test/ (one folder per class) and calibration/. See section
"Teach it your own classes" in docs/en/own-model.md.
"""

import argparse
import hashlib
import json
import random
import shutil
from pathlib import Path
from typing import Any

SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp"}
SIZE = 224
MEAN, SPREAD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
FEWEST = 10
CALIBRATION = 40


def find_photos(source: Path) -> "dict[str, list[Path]]":
    """Class -> its photos. The same photo twice counts once, so that none is both learned and tested."""
    classes: dict[str, list[Path]] = {}
    seen: dict[str, Path] = {}
    for folder in sorted(path for path in source.iterdir() if path.is_dir() and not path.name.startswith(".")):
        for photo in sorted(path for path in folder.rglob("*") if path.suffix.lower() in SUFFIXES):
            content = hashlib.sha256(photo.read_bytes()).hexdigest()
            if content in seen:
                if seen[content].relative_to(source).parts[0] != folder.name:
                    raise SystemExit(f"error: the same photo in two classes: {seen[content]} and {photo}")
                continue
            seen[content] = photo
            classes.setdefault(folder.name, []).append(photo)
    if len(classes) < 2:
        raise SystemExit(f"error: {source}: needs two folders or more, one per class, with photos in them")
    for name, photos in classes.items():
        if len(photos) < FEWEST:
            raise SystemExit(f"error: class '{name}' has {len(photos)} photos, needs {FEWEST}; 100 or more are better")
    return classes


def split(classes: "dict[str, list[Path]]", share: float) -> "tuple[dict[str, list[Path]], dict[str, list[Path]]]":
    """(to learn from, to test with), always the same for the same photos."""
    learn: dict[str, list[Path]] = {}
    test: dict[str, list[Path]] = {}
    for name, photos in classes.items():
        mixed = random.Random(0).sample(photos, len(photos))
        count = max(1, round(len(photos) * share))
        learn[name], test[name] = sorted(mixed[count:]), sorted(mixed[:count])
    return learn, test


def train(
    learn: "dict[str, list[Path]]", test: "dict[str, list[Path]]", options: argparse.Namespace
) -> "tuple[Any, float]":
    """The model of the last epoch: choosing the best by the test photos would make their result too good."""
    import torch
    from PIL import Image, ImageOps
    from torchvision import models, transforms

    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    names = list(learn)
    # As gemlift prepares photos: stretched to the input size.
    plain = [transforms.Resize((SIZE, SIZE)), transforms.ToTensor(), transforms.Normalize(MEAN, SPREAD)]
    varied = [
        transforms.RandomResizedCrop(SIZE, scale=(0.6, 1), ratio=(0.8, 1.25)),
        *([] if options.no_flip else [transforms.RandomHorizontalFlip()]),
        transforms.ColorJitter(0.2, 0.2, 0.2),
        *plain[1:],
    ]

    class Photos(torch.utils.data.Dataset[Any]):
        def __init__(self, photos: "dict[str, list[Path]]", change: "list[Any]") -> None:
            self.items = [(path, names.index(name)) for name, paths in photos.items() for path in paths]
            self.change = transforms.Compose(change)

        def __len__(self) -> int:
            return len(self.items)

        def __getitem__(self, index: int) -> "tuple[Any, int]":
            path, label = self.items[index]
            with Image.open(path) as file:
                return self.change(ImageOps.exif_transpose(file).convert("RGB")), label

    def batches(photos: "dict[str, list[Path]]", change: "list[Any]", mix: bool) -> Any:
        data = Photos(photos, change)
        single = mix and len(data) % 32 == 1  # one photo alone cannot be normalized
        return torch.utils.data.DataLoader(data, 32, mix, num_workers=options.workers, drop_last=single)

    model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)
    model.classifier[1] = torch.nn.Linear(model.last_channel, len(names))
    model.to(device)
    # A class with few photos counts as much as one with many.
    total = sum(map(len, learn.values()))
    weights = torch.tensor([total / len(names) / len(photos) for photos in learn.values()], device=device)
    loss_of = torch.nn.CrossEntropyLoss(weights, label_smoothing=0.1)
    known, new = model.features.parameters(), model.classifier.parameters()
    steps = torch.optim.AdamW([{"params": known, "lr": 3e-4}, {"params": new, "lr": 3e-3}], weight_decay=0.01)
    learning, testing = batches(learn, varied, True), batches(test, plain, False)
    pace = torch.optim.lr_scheduler.OneCycleLR(steps, [3e-4, 3e-3], total_steps=options.epochs * len(learning))
    right = 0.0
    for epoch in range(1, options.epochs + 1):
        model.train()
        lost = 0.0
        for pictures, labels in learning:
            steps.zero_grad()
            loss = loss_of(model(pictures.to(device)), labels.to(device))
            loss.backward()
            steps.step()
            pace.step()
            lost += loss.item() / len(learning)
        model.eval()
        with torch.no_grad():
            hits = [(model(p.to(device)).argmax(1).cpu() == y).float().sum().item() for p, y in testing]
        right = sum(hits) / sum(map(len, test.values()))
        print(
            f"epoch {epoch} of {options.epochs} on {device}: loss {lost:.3f}, {right:.1%} of the test photos right",
            flush=True,
        )
    return model.cpu(), right


def save(model: Any, learn: "dict[str, list[Path]]", test: "dict[str, list[Path]]", out: Path) -> None:
    import torch

    torch.onnx.export(
        model.eval(),
        (torch.zeros(1, 3, SIZE, SIZE),),
        str(out / "model.onnx"),
        input_names=["images"],
        output_names=["scores"],
        opset_version=18,
        dynamo=True,
        external_data=False,
    )
    (out / "labels.txt").write_text("".join(f"{name}\n" for name in learn), encoding="utf-8")
    for name, photos in test.items():
        copy(photos, out / "test" / name)
    # Evenly from all classes; from the learned photos, so that the test stays a test.
    share = max(1, CALIBRATION // len(learn))
    for name, photos in learn.items():
        copy(photos[:: max(1, len(photos) // share)][:share], out / "calibration", f"{name}-")


def copy(photos: "list[Path]", folder: Path, start: str = "") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for number, photo in enumerate(photos):
        shutil.copyfile(photo, folder / f"{start}{number:04}{photo.suffix.lower()}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Teach MobileNet v2 your own classes.")
    parser.add_argument("photos", type=Path, help="folder with one folder per class")
    parser.add_argument("--out", type=Path, default=Path("trained"), help="new folder (default: %(default)s)")
    parser.add_argument("--epochs", type=int, default=15, help="times each photo is seen (default: %(default)s)")
    parser.add_argument("--test-share", type=float, default=0.2, help="photos kept for the test (default: %(default)s)")
    parser.add_argument("--no-flip", action="store_true", help="if left and right matter, as with arrows or text")
    parser.add_argument("--workers", type=int, default=2, help="processes that read photos (default: %(default)s)")
    options = parser.parse_args()
    if options.out.exists():
        raise SystemExit(f"error: {options.out} exists; choose another folder with --out")
    learn, test = split(find_photos(options.photos), options.test_share)
    print(", ".join(f"{name}: {len(learn[name])} + {len(test[name])}" for name in learn), "(to learn + to test)")
    model, right = train(learn, test, options)
    options.out.mkdir(parents=True)
    save(model, learn, test, options.out)
    counts = {name: [len(learn[name]), len(test[name])] for name in learn}
    about = {"test_photos_right": round(right, 4), "photos_learned_and_tested": counts, "epochs": options.epochs}
    (options.out / "training.json").write_text(json.dumps(about, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"written: {options.out}")


if __name__ == "__main__":
    main()
