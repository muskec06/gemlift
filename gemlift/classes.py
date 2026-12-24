# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Classes from the output of a classification model. Used on the PC and on the board: needs only numpy."""

import re
from collections.abc import Sequence
from typing import Any, NamedTuple

import numpy as np

WORDNET = re.compile(r"n\d{8}\s+")
"""Number in front of each name in common ImageNet lists."""


class Guess(NamedTuple):
    label: int
    name: str
    probability: float


def read_labels(text: str) -> list[str]:
    """One class per line, in the order of the model's output."""
    return [WORDNET.sub("", line.strip(), count=1) for line in text.rstrip().splitlines()]


def best_classes(outputs: Sequence[Any], logits: bool, names: Sequence[str], count: int = 5) -> list[Guess]:
    """The most probable classes, best first. ValueError if the output or the names do not fit."""
    scores = np.asarray(outputs[0], dtype="float64")
    if len(outputs) != 1 or scores.size < 2 or scores.size != max(scores.shape):
        shapes = [list(np.shape(output)) for output in outputs]
        raise ValueError(f"expected one output with one score per class, got {shapes}")
    scores = scores.ravel()
    if names and len(names) != scores.size:
        raise ValueError(f"the label file has {len(names)} names, the model gives {scores.size} scores")
    if logits:
        scores = np.exp(scores - scores.max())
        scores /= scores.sum()
    order = np.argsort(-scores, kind="stable")[:count]
    return [Guess(i, names[i] if names else f"class {i}", float(scores[i])) for i in map(int, order)]
