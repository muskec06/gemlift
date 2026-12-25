# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from gemlift import kinds


def photos(middle: float, count: int, seed: int) -> list[Any]:
    """20 numbers that vary together; only the first differs between the classes."""
    numbers = np.random.default_rng(seed)
    rows = [np.full(20, numbers.normal()) + 0.1 * numbers.normal(size=20) for _ in range(count)]
    return [row + np.eye(20)[0] * middle for row in rows]


def test_a_few_photos_are_enough(tmp_path: Path) -> None:
    learned, told = kinds.learn({"left": photos(-2, 12, 1), "right": photos(2, 5, 2)})
    assert told == {"left": ["left"] * 12, "right": ["right"] * 5}
    learned.save(tmp_path / "classes.npz", "key")
    known = kinds.load(tmp_path / "classes.npz", "key")
    for name, middle in (("left", -2), ("right", 2)):
        found = [known.tell(row) for row in photos(middle, 50, 3)]
        assert [kind.nearest for kind in found] == [name] * 50
        assert sum(kind.name is None for kind in found) < 10
    assert {known.tell(row).name for row in photos(9, 20, 4)} == {None}


def test_what_does_not_fit(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="two classes or more, got 1"):
        kinds.learn({"left": photos(0, 5, 1)})
    with pytest.raises(ValueError, match="'right' has 2 photos, needs 3"):
        kinds.learn({"left": photos(0, 5, 1), "right": photos(1, 2, 1)})
    learned, _ = kinds.learn({"left": photos(0, 5, 1), "right": photos(1, 3, 1)})
    learned.save(tmp_path / "classes.npz", "one")
    with pytest.raises(ValueError, match="another compiled model"):
        kinds.load(tmp_path / "classes.npz", "two")
    with pytest.raises(ValueError, match="another model"):
        learned.tell(np.zeros(3))
