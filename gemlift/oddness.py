# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""How different an image is from photos of good parts, and where. No training; needs only numpy, also on the board.

A network trained on everyday images describes each photo in two ways:

- As a whole, by mean and spread of its feature maps. The good photos say how
  these numbers vary together; the distance from their middle, in the units of
  that variation (Mahalanobis), counts.
- By places, the cells of the smallest feature map. Each is compared with
  the places of all good photos, wherever they were; the distance to the most
  similar one counts, for the few places that differ most.

Both are put on one scale by what is usual for good photos, and added.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

FEWEST = 10
FOLDS = 40
SHRINK = 0.1
"""Few photos make some directions look as if they never varied; so much of the mean variance is mixed in."""
KNOWN_PLACES = 10_000
"""So many places of the good photos are kept, drawn evenly: more take memory and time on the board."""
ODDEST = 3

Rectangle = tuple[float, float, float, float]
"""x1, y1, x2, y2 in parts of the network's input, 0 to 1."""


class Seen(NamedTuple):
    whole: Any
    """[numbers]"""
    places: Any
    """[rows, columns, numbers]; [0, 0, 0] if the model gives no maps."""


def describe(outputs: Sequence[Any]) -> Seen:
    """What the network says about one image. `outputs`: feature maps [1, n, h, w], or [1, n]."""
    whole: list[Any] = []
    maps: list[Any] = []
    for output in outputs:
        values = np.asarray(output, dtype="float64")
        if values.ndim not in (2, 4) or len(values) != 1:
            raise ValueError(f"expected feature maps [1, n, h, w], got {list(values.shape)}")
        whole += [values[0]] if values.ndim == 2 else [values[0].mean((1, 2)), values[0].std((1, 2))]
        maps += [values[0]] if values.ndim == 4 else []
    return Seen(np.concatenate(whole), _places(maps))


def _places(maps: Sequence[Any]) -> Any:
    if not maps:
        return np.zeros((0, 0, 0), "float32")
    rows, columns = min(values.shape[1:] for values in maps)
    layers: list[Any] = []
    for values in maps:
        count, height, width = values.shape
        if height % rows or width % columns:
            raise ValueError(f"maps of {width}x{height} and {columns}x{rows}: the larger must be a multiple")
        layers.append(values.reshape(count, rows, height // rows, columns, width // columns).mean((2, 4)))
    return np.concatenate(layers).transpose(1, 2, 0).astype("float32")


class Good:
    """What good photos have in common. Oddness above 1 is beyond the limit."""

    def __init__(self, parts: "dict[str, Any]") -> None:
        self._parts = parts
        self._known = parts["places"].astype("float32")

    def oddness(self, seen: Seen) -> float:
        parts = self._parts
        if len(seen.whole) != len(parts["middle"]) or seen.places.shape[2] != len(parts["place_middle"]):
            raise ValueError("the good photos were seen by another model")
        distances = np.array([_distance(parts, seen.whole), _oddest(self._away(seen))])
        return float((distances / parts["usual"]).sum() / parts["limit"])

    def oddest_place(self, seen: Seen) -> "Rectangle | None":
        """The place least like any of a good photo, with its neighbours."""
        away = self._away(seen)
        if not away.size:
            return None
        rows, columns = away.shape
        row, column = divmod(int(away.argmax()), columns)
        x1, y1 = max(0, column - 1) / columns, max(0, row - 1) / rows
        return x1, y1, min(columns, column + 2) / columns, min(rows, row + 2) / rows

    def _away(self, seen: Seen) -> Any:
        parts = self._parts
        return _nearest((seen.places - parts["place_middle"]) / parts["place_spread"], self._known)

    def save(self, path: Path, model: str) -> None:
        np.savez(path, model=np.array(model), **self._parts)


def learn(photos: Sequence[Seen], false_alarms: float) -> "tuple[Good, list[float]]":
    """Also each photo's own oddness, judged by the others.

    The limit leaves the share `false_alarms` of the good photos above it.
    """
    if len(photos) < FEWEST:
        raise ValueError(f"needs at least {FEWEST} good photos, got {len(photos)}; 40 or more are better")
    table: Any = np.stack([photo.whole for photo in photos])
    places, about = _known_places(photos)
    owner = about.pop("owner")
    folds = min(len(photos), FOLDS)
    group = np.arange(len(photos)) % folds
    distances: Any = np.zeros((len(photos), 2))
    for fold in range(folds):
        others = _fit(table[group != fold])
        known = about["places"][group[owner] != fold].astype("float32")
        for index in np.flatnonzero(group == fold):
            distances[index] = _distance(others, table[index]), _oddest(_nearest(places[index], known))
    quantile: Any = np.quantile
    usual: Any = np.maximum(quantile(distances, 1 - false_alarms, axis=0), 1e-9)
    together: Any = (distances / usual).sum(1)
    limit = max(float(quantile(together, 1 - false_alarms)), 1e-9)
    good = Good({**_fit(table), **about, "usual": usual, "limit": np.array(limit)})
    return good, [float(value) / limit for value in together]


def _known_places(photos: Sequence[Seen]) -> "tuple[Any, dict[str, Any]]":
    """(places of each photo in the units of their variation, what to keep of them)."""
    places: Any = np.stack([photo.places for photo in photos])
    each, count = places.shape[1] * places.shape[2], places.shape[3]
    flat: Any = places.reshape(-1, count) if each else np.zeros((0, count))
    middle, spread = np.zeros(count), np.ones(count)
    if each:
        middle, spread = flat.mean(0), flat.std(0) + 1e-3 * np.abs(flat).mean() + 1e-6
    places = ((places - middle) / spread).astype("float32")
    order = np.sort(np.random.default_rng(0).permutation(len(flat))[:KNOWN_PLACES])
    kept = ((flat[order] - middle) / spread).astype("float16")
    return places, {"place_middle": middle, "place_spread": spread, "places": kept, "owner": order // max(1, each)}


def _nearest(places: Any, known: Any) -> Any:
    """[rows, columns]: distance of each place to the most similar known one."""
    rows, columns, count = places.shape
    if not places.size:
        return np.zeros((rows, columns))
    new, old = places.reshape(-1, count).astype("float32"), known
    squares = np.einsum("ij,ij->i", new, new)[:, None] + np.einsum("ij,ij->i", old, old) - 2 * new @ old.T
    return np.sqrt(np.maximum(squares.min(1), 0)).reshape(rows, columns)


def _oddest(away: Any) -> float:
    return float(np.sort(away, axis=None)[-ODDEST:].mean()) if away.size else 0.0


def load(path: Path, model: str) -> Good:
    """`model`: key of the compiled model; another one's numbers mean something else."""
    try:
        with np.load(path, allow_pickle=False) as file:
            parts = {name: file[name] for name in file.files}
        owner = str(parts.pop("model"))
        parts["places"]  # not in files of older versions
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
