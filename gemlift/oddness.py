# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""How different an image is from photos of good parts. No training; needs only numpy, on the PC and on the board.

A network trained on everyday images describes each photo: mean and spread of
its feature maps. The good photos say how these numbers vary together. The
distance from their middle, in the units of that variation (Mahalanobis), is
the oddness of a new photo.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

FEWEST = 10
FOLDS = 40
SHRINK = 0.1
"""Few photos make some directions look as if they never varied; so much of the mean variance is mixed in."""


def describe(outputs: Sequence[Any]) -> Any:
    """One row of numbers for an image. `outputs`: feature maps [1, n, h, w], or [1, n]."""
    parts: list[Any] = []
    for output in outputs:
        values = np.asarray(output, dtype="float64")
        if values.ndim not in (2, 4) or len(values) != 1:
            raise ValueError(f"expected feature maps [1, n, h, w], got {list(values.shape)}")
        parts += [values[0]] if values.ndim == 2 else [values[0].mean((1, 2)), values[0].std((1, 2))]
    return np.concatenate(parts)


class Good:
    """What good photos have in common. Oddness above 1 is beyond the limit."""

    def __init__(self, parts: "dict[str, Any]") -> None:
        self._parts = parts

    def oddness(self, row: Any) -> float:
        if len(row) != len(self._parts["middle"]):
            raise ValueError("the good photos were seen by another model")
        return _distance(self._parts, row) / float(self._parts["limit"])

    def save(self, path: Path, model: str) -> None:
        np.savez(path, model=np.array(model), **self._parts)


def learn(rows: Sequence[Any], false_alarms: float) -> "tuple[Good, list[float]]":
    """Also each photo's own oddness, judged by the others.

    The limit leaves the share `false_alarms` of the good photos above it.
    """
    if len(rows) < FEWEST:
        raise ValueError(f"needs at least {FEWEST} good photos, got {len(rows)}; 40 or more are better")
    table = np.stack(rows)
    folds = min(len(table), FOLDS)
    group = np.arange(len(table)) % folds
    distances = np.zeros(len(table))
    for fold in range(folds):
        others = _fit(table[group != fold])
        for index in np.flatnonzero(group == fold):
            distances[index] = _distance(others, table[index])
    limit = max(float(np.quantile(distances, 1 - false_alarms)), 1e-9)
    return Good({**_fit(table), "limit": np.array(limit)}), [float(distance) / limit for distance in distances]


def load(path: Path, model: str) -> Good:
    """`model`: key of the compiled model; another one's numbers mean something else."""
    try:
        with np.load(path, allow_pickle=False) as file:
            parts = {name: file[name] for name in file.files}
        owner = str(parts.pop("model"))
    except (KeyError, ValueError) as exc:
        raise ValueError(f"{path}: not a file written by --learn") from exc
    if owner != model:
        raise ValueError(f"{path}: learned with another compiled model; run --learn again")
    return Good(parts)


def _fit(table: Any) -> "dict[str, Any]":
    middle = table.mean(0)
    # A value that never varied may still differ in a new photo: no division by zero.
    spread = table.std(0) + 1e-3 * np.abs(table).mean() + 1e-6
    decompose: Any = np.linalg.svd
    _, sizes, directions = decompose((table - middle) / spread, full_matrices=False)
    variances = sizes**2 / (len(table) - 1)
    return {"middle": middle, "spread": spread, "directions": directions, "variances": variances}


def _distance(parts: "dict[str, Any]", row: Any) -> float:
    away = (row - parts["middle"]) / parts["spread"]
    along = parts["directions"] @ away
    rest = max(0.0, float(away @ away - along @ along))
    common = max(SHRINK * float(parts["variances"].sum()) / len(row), 1e-12)  # 0 if all photos are the same
    known = float((along**2 / ((1 - SHRINK) * parts["variances"] + common)).sum())
    return float(np.sqrt((known + rest / common) / len(row)))
