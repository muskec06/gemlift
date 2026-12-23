# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Find objects in a folder of images, on the board. Installed by `gemlift package`."""

import argparse
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from gemlift.boxes import Found, read_boxes_labels
from gemlift.onboard.artifact import read_record
from gemlift.onboard.doctor import detect_board
from gemlift.onboard.run import load_runtime, placement
from gemlift.preprocess import load_image, open_upright

SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp"}
SETTINGS = "app.json"
RESULT = "detections.json"
LOG = "log.txt"


def detect(package: Path, images: "list[Path]", min_score: float) -> "tuple[dict[str, Any], list[list[Found]]]":
    """What detections.json holds, and the boxes per image."""
    record = read_record(package / "model")
    settings = json.loads((package / SETTINGS).read_text(encoding="utf-8"))
    spec, preprocessing = record["input"], record["preprocessing"]
    board = detect_board()
    parts: list[dict[str, float]] = []
    boxes: list[list[Found]] = []
    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        session = load_runtime(record["board"]).Session(package / "model", Path(work))
        for path in images:
            size: tuple[int, int] = open_upright(str(path)).size
            outputs, milliseconds = session.run({spec["name"]: load_image(str(path), spec, preprocessing)})
            parts.append(milliseconds)
            letterbox = preprocessing["resize"] == "letterbox"
            found = read_boxes_labels(outputs, size, spec["shape"], letterbox, settings["nms_iou"])
            boxes.append([item for item in found if item.score >= min_score])
        nodes = session.close()
    names: list[str] = settings["classes"]
    result = {
        "model": record["name"],
        "ran_on": placement(record["result"]["subgraphs"], parts, nodes, board is not None),
        "images": [
            {"file": path.name, "objects": [_as_json(item, names) for item in found]}
            for path, found in zip(images, boxes, strict=True)
        ],
    }
    return result, boxes


def class_name(label: int, names: "list[str]") -> str:
    return names[label] if label < len(names) else f"class {label}"


def _as_json(item: Found, names: "list[str]") -> "dict[str, Any]":
    box = [round(value, 1) for value in item.box[:4]]
    return {"class": class_name(item.box.label, names), "score": round(item.score, 3), "box": box}


def draw(path: Path, found: "list[Found]", names: "list[str]", target: Path) -> None:
    drawing: Any = importlib.import_module("PIL.ImageDraw")
    image = open_upright(str(path)).convert("RGB")
    pen, font = drawing.Draw(image), importlib.import_module("PIL.ImageFont").load_default()
    for item in found:
        pen.rectangle(item.box[:4], outline=(255, 64, 0), width=3)
        text, corner = f"{class_name(item.box.label, names)} {item.score:.2f}", (item.box.x1 + 4, item.box.y1 + 4)
        width, height = font.getmask(text).size  # textbbox fails with Pillow 9.0 and this font
        pen.rectangle((*corner, corner[0] + width + 4, corner[1] + height + 6), fill=(255, 64, 0))
        pen.text((corner[0] + 2, corner[1] + 1), text, fill=(255, 255, 255), font=font)
    image.save(target)


def _own_output(out: Path) -> Any:
    """The vendor libraries print to standard output until the process ends: send that to a log, return the real one."""
    out.mkdir(parents=True, exist_ok=True)
    real = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    with (out / LOG).open("wb") as log:
        os.dup2(log.fileno(), 1)
    return real


def _give_to_caller(out: Path) -> None:
    """Started with sudo, the results would belong to root and the user could not delete them."""
    if os.geteuid() == 0 and os.environ.get("SUDO_UID", "").isdigit() and os.environ.get("SUDO_GID", "").isdigit():
        for path in (out, *out.iterdir()):
            os.chown(path, int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"]), follow_symlinks=False)


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description="Find objects in images.")
    parser.add_argument("images", type=Path, help="an image, or a folder of images")
    parser.add_argument(
        "--out", type=Path, default=Path("detections"), help=f"folder for {RESULT} (default: %(default)s)"
    )
    parser.add_argument("--draw", action="store_true", help="also save copies of the images with the boxes")
    parser.add_argument("--min-score", type=float, default=0.3, help="leave out boxes below this, default: 0.3")
    parser.add_argument("--package", type=Path, required=True, help=argparse.SUPPRESS)  # set by the start script
    args = parser.parse_args(argv)
    created = not args.out.exists()  # a folder that was there keeps its owners
    say = _own_output(args.out)
    source: Path = args.images
    images = sorted(p for p in source.iterdir() if p.suffix.lower() in SUFFIXES) if source.is_dir() else [source]
    try:
        if not images:
            raise ValueError(f"{source}: no images ({', '.join(sorted(SUFFIXES))})")
        result, boxes = detect(args.package, images, args.min_score)
        (args.out / RESULT).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.draw:
            names = json.loads((args.package / SETTINGS).read_text(encoding="utf-8"))["classes"]
            for path, found in zip(images, boxes, strict=True):
                draw(path, found, names, args.out / f"{path.stem}.boxes{path.suffix}")
    except Exception as exc:  # the vendor runtime raises many types; users need the reason, not a traceback
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        if created:
            _give_to_caller(args.out)
    say.write(f"ran on: {result['ran_on']}\n")
    for entry in result["images"]:
        objects = ", ".join(f"{found['class']} {found['score']:.2f}" for found in entry["objects"])
        say.write(f"{entry['file']}: {objects or 'nothing'}\n")
    say.write(f"written: {args.out / RESULT}\n")
    say.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
