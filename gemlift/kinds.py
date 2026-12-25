# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Tell classes apart from a few photos of each, without training; needs only numpy, on the PC and on the board.

Takes the numbers of `oddness.describe` for a whole photo. All classes share one
picture of how these numbers vary inside a class; a new photo belongs to the class
whose middle is nearest in the units of that variation (linear discriminant
analysis). A photo far from all of them belongs to none.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

FEWEST = 3
FOLDS = 10
SHRINK = 0.1
"""Few photos cannot show how all numbers vary together; so much of the mean variance is mixed in."""
FAR = 1.5
"""A photo is of no known class if it is so many times farther from it than the farthest of its
own photos was."""


class Kind(NamedTuple):
    name: "str | None"
    """None: like no class it knows."""
    nearest: str
    distance: float
    """To the nearest class; above 1 the photo is like none."""


class Kinds:
    def __init__(self, parts: "dict[str, Any]") -> None:
        self._parts = parts

    def tell(self, row: Any) -> Kind:
        parts = self._parts
        if len(row) != len(parts["spread"]):
            raise ValueError("the classes were learned with another model")
        distances = _distances(parts, row)
        best = int(distances.argmin())
        distance = float(distances[best] / parts["limits"][best])
        name = str(parts["names"][best])
        return Kind(name if distance <= 1 else None, name, distance)

    def save(self, path: Path, model: str) -> None:
        np.savez(path, model=np.array(model), **self._parts)


def learn(photos: Mapping[str, Sequence[Any]]) -> "tuple[Kinds, dict[str, list[str]]]":
    """`photos`: class -> one row for each photo. Also what each photo is told as by the others."""
    if len(photos) < 2:
        raise ValueError(f"needs two classes or more, got {len(photos)}")
    for name, rows in photos.items():
        if len(rows) < FEWEST:
            raise ValueError(f"class '{name}' has {len(rows)} photos, needs {FEWEST}; 10 or more are better")
    tables = {name: np.stack(rows) for name, rows in photos.items()}
    names = list(tables)
    told: dict[str, list[str]] = {name: [""] * len(table) for name, table in tables.items()}
    farthest = np.zeros(len(names))
    for fold in range(min(FOLDS, max(map(len, tables.values())))):
        others = _fit({name: np.delete(table, np.s_[fold::FOLDS], axis=0) for name, table in tables.items()})
        for number, (name, table) in enumerate(tables.items()):
            for index in range(fold, len(table), FOLDS):
                distances = _distances(others, table[index])
                told[name][index] = names[int(distances.argmin())]
                farthest[number] = max(farthest[number], float(distances[number]))
    return Kinds({**_fit(tables), "limits": np.maximum(farthest * FAR, 1e-9)}), told


def load(path: Path, model: str) -> Kinds:
    """`model`: key of the compiled model; another one's numbers mean something else."""
    try:
        with np.load(path, allow_pickle=False) as file:
            parts = {name: file[name] for name in file.files}
        owner = str(parts.pop("model"))
        parts["names"]  # not in files of --learn
    except (KeyError, ValueError) as exc:
        raise ValueError(f"{path}: not a file written by --learn-classes") from exc
    if owner != model:
        raise ValueError(f"{path}: learned with another compiled model; run --learn-classes again")
    return Kinds(parts)


def _fit(tables: "Mapping[str, Any]") -> "dict[str, Any]":
    everything: Any = np.concatenate(list(tables.values()))
    spread = everything.std(0) + 1e-3 * np.abs(everything).mean() + 1e-6
    middles: Any = np.stack([table.mean(0) for table in tables.values()]) / spread
    inside: Any = np.concatenate(
        [table / spread - middle for table, middle in zip(tables.values(), middles, strict=True)]
    )
    decompose: Any = np.linalg.svd
    _, sizes, directions = decompose(inside, full_matrices=False)
    variances = sizes**2 / max(1, len(everything) - len(tables))
    common = max(float(variances.sum()) / len(spread), 1e-6)
    return {
        "names": np.array(list(tables)),
        "spread": spread,
        "middles": middles,
        "directions": directions,
        "variances": (1 - SHRINK) * variances + SHRINK * common,
        "common": np.array(SHRINK * common),
    }


def _distances(parts: "dict[str, Any]", row: Any) -> Any:
    """To the middle of each class."""
    away = row / parts["spread"] - parts["middles"]
    along = away @ parts["directions"].T
    rest = np.maximum((away**2).sum(1) - (along**2).sum(1), 0)
    return np.sqrt(((along**2 / parts["variances"]).sum(1) + rest / parts["common"]) / len(row))
