# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Image file to model input, as the manifest's preprocessing section says.

Runs in the compile container and on the board too, and needs only numpy and
Pillow, so it imports nothing else from gemlift.
"""

import importlib
from collections.abc import Sequence
from typing import Any


def open_upright(path: str) -> Any:
    """Phones store photos sideways with a note how to turn them; the model needs them turned."""
    pillow: Any = importlib.import_module("PIL.Image")
    with pillow.open(path) as file:
        file.load()
        return importlib.import_module("PIL.ImageOps").exif_transpose(file) or file


def load_image(path: str, spec: "dict[str, Any]", preprocessing: "dict[str, Any]") -> Any:
    """`spec`: the manifest's input (shape, dtype); returns an array of that shape and type."""
    return prepare(open_upright(path), spec, preprocessing)


def prepare(image: Any, spec: "dict[str, Any]", preprocessing: "dict[str, Any]") -> Any:
    """The same for an opened Pillow image."""
    numpy: Any = importlib.import_module("numpy")
    pillow: Any = importlib.import_module("PIL.Image")
    _, channels, height, width = spec["shape"]
    antialias = preprocessing.get("antialias", True)
    image = image.convert("L" if channels == 1 else "RGB")
    if preprocessing["resize"] == "letterbox":
        # Top-left corner, padding right and below, as YOLOX does.
        ratio = min(width / image.width, height / image.height)
        size = max(1, int(image.width * ratio)), max(1, int(image.height * ratio))
        color = preprocessing["pad_value"]
        canvas = pillow.new(image.mode, (width, height), color if channels == 1 else (color,) * 3)
        canvas.paste(_resize(image, size, antialias), (0, 0))
        image = canvas
    else:
        image = _resize(image, (width, height), antialias)
    pixels = numpy.asarray(image, dtype="uint8").reshape(height, width, channels)
    if preprocessing["color_order"] == "BGR":
        pixels = pixels[:, :, ::-1]
    return normalize(pixels.transpose(2, 0, 1)[None], spec["dtype"], preprocessing["mean"], preprocessing["scale"])


def _resize(image: Any, size: "tuple[int, int]", antialias: bool) -> Any:
    """Bilinear. With antialias as Pillow and torchvision do it, without as OpenCV does."""
    pillow: Any = importlib.import_module("PIL.Image")
    bilinear = pillow.BILINEAR  # not Resampling.BILINEAR: Ubuntu 22.04 has Pillow 9.0
    if antialias:
        return image.resize(size, bilinear)
    steps = (image.width / size[0], 0, 0, 0, image.height / size[1], 0)
    return image.transform(size, pillow.AFFINE, steps, bilinear)


def normalize(pixels: Any, dtype: str, mean: "Sequence[float]", scale: "Sequence[float]") -> Any:
    """NCHW pixel values 0..255 to the input type. Integer inputs get the pixels themselves, int8 shifted by 128."""
    numpy: Any = importlib.import_module("numpy")
    if dtype == "uint8":
        return numpy.ascontiguousarray(pixels, dtype="uint8")
    if dtype == "int8":
        return numpy.ascontiguousarray(pixels.astype("int16") - 128, dtype="int8")
    per_channel = [numpy.array(values, dtype="float32").reshape(1, -1, 1, 1) for values in (mean, scale)]
    return numpy.ascontiguousarray((pixels.astype("float32") - per_channel[0]) * per_channel[1], dtype="float32")
