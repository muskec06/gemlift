# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""How often a compiled classification model gives the CPU's answer. Needs images, no labels."""

import tempfile
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from gemlift.scoring import run_on_pc


class Agreement(NamedTuple):
    images: int
    best: int
    """Images for which the CPU's best class is also the emulation's."""
    best_five: int
    """Images for which it is among the emulation's best five."""


class AgreementError(Exception):
    """The model's output is not one score per class."""


def measure_agreement(folder: Path, images: list[Path], vendor_dir: Path) -> Agreement:
    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        sides: list[list[Any]] = []
        for place in ("cpu", "emulation"):
            out = Path(work) / place
            run_on_pc(folder, images, out, place, vendor_dir)
            if any(out.glob("*.1.npy")):
                raise AgreementError("the model has more than one output; this is for classification models")
            sides.append([np.load(path) for path in sorted(out.glob("*.0.npy"))])
    return compare(*sides)


def score_agreement(folder: Path, images: list[Path], vendor_dir: Path) -> tuple[float, str]:
    """For `tune`."""
    kept = measure_agreement(folder, images, vendor_dir)
    return kept.best / kept.images, f"same best class in {kept.best} of {kept.images} images"


def compare(cpu: "list[Any]", emulation: "list[Any]") -> Agreement:
    best = best_five = 0
    for expected, actual in zip(cpu, emulation, strict=True):
        if expected.size < 2 or expected.size != max(expected.shape):
            raise AgreementError(f"output of shape {list(expected.shape)}; this is for classification models")
        scores = actual.ravel()
        if scores.min() == scores.max():
            continue  # the same score for every class is no answer
        order = np.argsort(-scores.astype("float64"), kind="stable")
        answer = int(expected.argmax())
        best += int(order[0] == answer)
        best_five += int(answer in order[:5])
    return Agreement(len(cpu), best, best_five)
