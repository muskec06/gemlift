# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Write a first gemlift.yaml from an ONNX file: everything the file says, nothing guessed."""

import os
import re
from enum import Enum
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import yaml
from pydantic import ValidationError

from gemlift.download import file_sha256
from gemlift.model.graph import DTYPES, GraphInput, read_graph
from gemlift.model.manifest import ModelManifest, load_manifest


class CreateError(Exception):
    """No manifest can be written for this model."""


class Pixels(str, Enum):
    """What the model was trained with. Values: mean and scale for pixels 0..255."""

    imagenet = "imagenet"
    zero_to_one = "0..1"
    minus_one_to_one = "-1..1"
    raw = "0..255"


NORMALIZATION: dict[Pixels, tuple[list[float], list[float]]] = {
    Pixels.imagenet: ([123.675, 116.28, 103.53], [0.017125, 0.017507, 0.017429]),
    Pixels.zero_to_one: ([0.0], [0.003922]),
    Pixels.minus_one_to_one: ([127.5], [0.007843]),
    Pixels.raw: ([0.0], [1.0]),
}


def settings_like(example: Path, classes: list[str] | None) -> dict[str, Any]:
    """What a manifest says about reading images and answers, for a model trained from its model.

    `classes`: names that replace the example's, where the manifest itself lists them.
    """
    load_manifest(example)
    data: dict[str, Any] = yaml.safe_load(example.read_text(encoding="utf-8"))
    compile_settings: dict[str, Any] = data.pop("compile", {})
    if set(compile_settings) - {"options"}:
        raise CreateError(
            f"{example}: its compile settings name parts of that one model; write the manifest without it"
        )
    for own in ("name", "source", "input", "target", "calibration_set", "test_set"):
        data.pop(own, None)
    data.get("classification", {}).pop("labels", None)
    for section in data.values():
        if isinstance(section, dict) and "classes" in section:
            if not classes:
                raise CreateError("--like this example needs --labels, the class names of your model")
            section["classes"] = classes
    return data | ({"compile": compile_settings} if compile_settings else {})


def is_url(model: str) -> bool:
    return urlparse(model).scheme == "https"


def default_name(model: str) -> str:
    """A valid name made from the file's name."""
    stem = Path(unquote(urlparse(model).path) if is_url(model) else model).stem.lower()
    return re.sub(r"[^a-z0-9]+", "-", stem).strip("-") or "model"


def build_manifest(
    file: Path,
    url: str,
    name: str,
    task: str,
    license_id: str,
    pixels: Pixels,
    color_order: str,
    size: tuple[int, int] | None,
    images: Path | None,
    folder: Path,
    board: str,
    sdk: str,
    labels: dict[str, str] | None = None,
    test_images: Path | None = None,
    like: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The manifest for `file` as plain data. `size` is width, height; `folder` is where the manifest goes.

    `labels`: url, sha256 and license of a label file. `like`: from `settings_like`, wins over what is derived.
    """
    graph = read_graph(file)
    inputs = graph.inputs
    if len(inputs) != 1:
        raise CreateError(f"the model has {len(inputs)} inputs, only one is supported")
    shape = _fixed_shape(inputs[0], size)
    if inputs[0].dtype not in DTYPES.values():
        raise CreateError(f"input type {inputs[0].dtype} is not supported; export in float32")
    mean, scale = NORMALIZATION[pixels]
    if pixels is Pixels.imagenet and shape[1] != 3:
        raise CreateError("imagenet normalization needs a model with 3 channels")
    repeat = shape[1] if len(mean) == 1 else 1
    data: dict[str, Any] = {
        "name": name,
        "task": task,
        "format": "onnx",
        "source": {"url": url, "sha256": file_sha256(file), "license": license_id},
        "input": {"name": inputs[0].name, "shape": shape, "dtype": inputs[0].dtype},
        "preprocessing": {
            "mean": mean * repeat,
            "scale": scale * repeat,
            "color_order": color_order,
            "resize": "stretch",
        },
        "target": {"board": board, "sdk": sdk},
    }
    if like is not None:
        data |= like
        if labels and "classification" in data:
            data["classification"]["labels"] = labels
    elif task == "classification":
        ends = {node.op for node in graph.nodes[-2:]}  # the softmax may be followed by a reshape
        section: dict[str, Any] = {"output": "probabilities" if "Softmax" in ends else "logits"}
        data["classification"] = section | ({"labels": labels} if labels else {})
    if images is not None:
        data["calibration_set"] = os.path.relpath(images, folder)
    if test_images is not None:
        data["test_set"] = os.path.relpath(test_images, folder)
    try:
        ModelManifest.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise CreateError(f"{'.'.join(map(str, first['loc']))}: {first['msg']}") from exc
    return data


def manifest_text(data: dict[str, Any]) -> str:
    body = yaml.safe_dump(data, sort_keys=False, default_flow_style=None, allow_unicode=True, width=1000)
    return "# Written by 'gemlift model init'. All fields: docs/en/own-model.md\n" + body


def _fixed_shape(model_input: GraphInput, size: tuple[int, int] | None) -> list[int]:
    shape = list(model_input.shape)
    text = "[" + ", ".join("?" if n is None else str(n) for n in shape) + "]"
    if len(shape) != 4 or shape[0] not in (None, 1) or shape[1] not in (1, 3):
        raise CreateError(f"input '{model_input.name}' is {text}; only images as [1, 1 or 3, height, width] fit")
    if size is None and None in shape[2:]:
        raise CreateError(f"input '{model_input.name}' is {text}, without a fixed size; choose one with --size 640x480")
    width, height = size or (None, None)
    wanted = [1, shape[1], height or shape[2], width or shape[3]]
    if any(have not in (None, want) for have, want in zip(shape, wanted, strict=True)):
        raise CreateError(f"input '{model_input.name}' is {text}; --size does not fit")
    return [int(n) for n in wanted if n is not None]
