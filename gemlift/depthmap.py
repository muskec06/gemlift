# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Near and far from the output of a depth model. Used on the PC and on the board: needs only numpy.

Such a model knows no meters: its numbers can be compared within one image only.
"""

from collections.abc import Sequence
from typing import Any

import numpy as np

from gemlift.classmap import places

COLORS = (0, 0, 40), (90, 20, 120), (200, 60, 80), (250, 150, 40), (255, 250, 160)
"""From far to near."""
ROWS, COLUMNS = ("top", "middle", "bottom"), ("left", "center", "right")


def read_nearness(
    outputs: Sequence[Any],
    larger: str,
    size: tuple[int, int],
    shape: Sequence[int],
    letterbox: bool,
    grid: "tuple[int, int] | None" = None,
) -> Any:
    """float32 [height, width] for the image of `size` (width, height), more is nearer. `larger`: near or far."""
    if len(outputs) != 1 or outputs[0].ndim not in (3, 4) or outputs[0].size != np.prod(outputs[0].shape[-2:]):
        raise ValueError(f"output is not [1, height, width]: {[list(o.shape) for o in outputs]}")
    values = outputs[0].reshape(outputs[0].shape[-2:]).astype("float32")
    y, x = places(size, shape, values.shape, letterbox, grid)
    return values[y[:, None], x] * (1 if larger == "near" else -1)


def levels(nearness: Any) -> Any:
    """uint8, 0 the farthest and 255 the nearest of this image."""
    low, high = float(nearness.min()), float(nearness.max())
    return np.rint((nearness - low) * (255 / (high - low) if high > low else 0)).astype("uint8")


def ninths(level: Any) -> "list[list[float]]":
    """Mean nearness, 0 to 1, of the image cut into three rows and three columns."""
    rows = [np.array_split(row, 3, axis=1) for row in np.array_split(level, 3, axis=0)]
    return [[round(float(part.mean()) / 255, 3) if part.size else 0.0 for part in row] for row in rows]


def nearest_text(near: "list[list[float]]") -> str:
    """nearest bottom left, farthest top center"""
    parts = [(value, f"{ROWS[i]} {COLUMNS[j]}") for i, row in enumerate(near) for j, value in enumerate(row)]
    if min(parts)[0] == max(parts)[0]:
        return "all equally near"
    return f"nearest {max(parts)[1]}, farthest {min(parts)[1]}"


def colors() -> "list[tuple[int, int, int]]":
    """One per level."""
    steps = np.linspace(0, 255, len(COLORS))
    bands: list[list[float]] = [np.interp(range(256), steps, band).tolist() for band in zip(*COLORS, strict=True)]
    return [(int(red), int(green), int(blue)) for red, green, blue in zip(*bands, strict=True)]
