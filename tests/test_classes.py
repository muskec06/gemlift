# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import numpy as np
import pytest

from gemlift.classes import Guess, best_classes, read_labels


def test_labels_in_order() -> None:
    assert read_labels("n01440764 tench, Tinca tinca\ncat\n\ndog\n\n") == ["tench, Tinca tinca", "cat", "", "dog"]


def test_best_classes() -> None:
    logits = np.log(np.array([[0.2, 0.7, 0.1]], dtype="float32"))
    first, second = best_classes([logits], True, ["a", "b", "c"], 2)
    assert (first.label, first.name, second.name) == (1, "b", "a")
    assert first.probability == pytest.approx(0.7)
    assert best_classes([np.array([[[0.25]], [[0.75]]])], False, [], 1) == [Guess(1, "class 1", 0.75)]


def test_what_does_not_fit() -> None:
    with pytest.raises(ValueError, match="2 names, the model gives 3 scores"):
        best_classes([np.zeros((1, 3))], True, ["a", "b"])
    for outputs in ([np.zeros((4, 5))], [np.zeros(3), np.zeros(3)]):
        with pytest.raises(ValueError, match="one score per class"):
            best_classes(outputs, True, [])
