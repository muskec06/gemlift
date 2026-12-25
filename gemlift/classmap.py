# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""The class of each pixel, from the output of a segmentation model. On the PC and on the board: needs only numpy."""

from collections.abc import Sequence
from typing import Any

import numpy as np

BACKGROUND = 0


def read_class_map(
    outputs: Sequence[Any],
    size: tuple[int, int],
    shape: Sequence[int],
    letterbox: bool,
    grid: "tuple[int, int] | None" = None,
) -> Any:
    """uint8 [height, width], the class of each pixel of the original image of `size` (width, height).

    `grid`: a smaller width and height to spread over the image, for less work.
    """
    if len(outputs) != 1 or outputs[0].ndim != 4 or len(outputs[0]) != 1:
        raise ValueError(f"output is not [1, 1 or classes, height, width]: {[list(o.shape) for o in outputs]}")
    layers = outputs[0][0]
    y, x = places(size, shape, layers.shape[1:], letterbox, grid)
    if len(layers) == 1:
        return layers[0][y[:, None], x].astype("uint8")
    # Choosing the pixels first is quicker than the best class of all, if there are fewer of them.
    return layers[:, y[:, None], x].argmax(axis=0).astype("uint8")


def places(
    size: tuple[int, int],
    shape: Sequence[int],
    cells: Sequence[int],
    letterbox: bool,
    grid: "tuple[int, int] | None" = None,
) -> "tuple[Any, Any]":
    """Rows and columns of an output map with `cells` (rows, columns) for each pixel of the image, or of `grid`."""
    rows, columns = cells
    scale_x, scale_y = shape[3] / size[0], shape[2] / size[1]
    if letterbox:
        scale_x = scale_y = min(scale_x, scale_y)
    width, height = grid or size
    # Middle of each wanted pixel, in the input, then in the output, which may be smaller.
    x = (np.arange(width) + 0.5) * size[0] / width * scale_x * columns / shape[3]
    y = (np.arange(height) + 0.5) * size[1] / height * scale_y * rows / shape[2]
    return np.minimum(y.astype("int64"), rows - 1), np.minimum(x.astype("int64"), columns - 1)


def shares(classes: Any, names: "Sequence[str]") -> "dict[str, float]":
    """Share of the image per class that is on it, without the background, the largest first."""
    counts = np.bincount(classes.ravel(), minlength=len(names))
    if len(counts) > len(names):
        raise ValueError(f"the model gives class {len(counts) - 1}, the manifest names {len(names)}")
    order: list[int] = np.argsort(-counts, kind="stable").tolist()
    return {names[i]: round(float(counts[i]) / classes.size, 4) for i in order if counts[i] and i != BACKGROUND}


def palette(count: int) -> "list[tuple[int, int, int]]":
    """Black for the background, then colors far apart, always the same."""
    colors = [(0, 0, 0)]
    for index in range(1, count):
        turn = index * 0.618034 % 1 * 6
        ramp = int(255 * (1 - abs(turn % 2 - 1)))
        base = [(255, ramp, 0), (ramp, 255, 0), (0, 255, ramp), (0, ramp, 255), (ramp, 0, 255), (255, 0, ramp)]
        red, green, blue = base[int(turn)]
        light = (1.0, 0.65, 0.85)[index % 3]
        colors.append((int(red * light), int(green * light), int(blue * light)))
    return colors
