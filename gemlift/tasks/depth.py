# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Near and far for each pixel, from one camera."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np

from gemlift.accuracy import LabelError
from gemlift.apps import depth
from gemlift.depthmap import levels, nearest_text, ninths, read_nearness
from gemlift.download import file_sha256
from gemlift.model.manifest import DepthOutput, ModelManifest
from gemlift.preprocess import open_upright
from gemlift.tasks.base import Application, Labelled, Outputs

DISTANCES, KNOWN = "_depth.npy", "_depth_mask.npy"
"""Beside photo.png, as in the data set DIODE: distances [h, w], and 1 where they were measured."""


class Depth:
    section = "depth"

    def class_names(self, manifest: ModelManifest, models_dir: Path) -> list[str]:
        return []

    def answer(
        self,
        manifest: ModelManifest,
        record: "dict[str, Any]",
        names: list[str],
        outputs: Outputs,
        image: Path,
        min_score: float,
        drawing: "Path | None",
    ) -> str:
        level = levels(_nearness(manifest, outputs, open_upright(str(image)).size))
        if drawing is not None:
            depth.draw(level, drawing)
        return nearest_text(ninths(level))

    def read_labels(
        self, manifest: ModelManifest, source: Path, images: list[Path], models_dir: Path
    ) -> list[tuple[str, str]]:
        """File with the distances and its SHA256, per image."""
        files = [image.with_name(image.stem + DISTANCES) for image in images]
        if missing := [file.name for file in files if not file.is_file()]:
            raise LabelError(f"{source}: accuracy of depth needs the measured distances: no {missing[0]}")
        return [(str(file), file_sha256(file)) for file in files]

    def score(self, test: Labelled, outputs: Iterable[Outputs]) -> dict[str, float]:
        """Means over the images; both metrics as usual for models that know no meters."""
        how = _how(test.manifest)
        results: list[tuple[float, float]] = []
        for (file, _), arrays in zip(test.truth, outputs, strict=True):
            real, known = _measured(Path(file))
            nearness = _nearness(test.manifest, arrays, (real.shape[1], real.shape[0]))
            results.append(compare(nearness[known], real[known], how.larger))
        return {
            "delta_1": sum(result[0] for result in results) / len(results),
            "abs_rel": sum(result[1] for result in results) / len(results),
        }

    def application(self, manifest: ModelManifest, models_dir: Path) -> Application:
        settings = _how(manifest).model_dump(mode="json")
        return Application("depth", "Shows what is near and what is far", settings, ("classmap.py", "depthmap.py"))

    def output_kind(self, manifest: ModelManifest) -> None:
        return None

    def label_source(self, manifest: ModelManifest) -> None:
        return None


def compare(nearness: Any, real: Any, larger: str) -> tuple[float, float]:
    """(share of the pixels less than 25 % off, mean relative error), after fitting scale and shift to the image.

    The fit is done in what the model gives: 1 / distance if more is nearer, else the distance.
    """
    wanted = 1 / real if larger == "near" else -real
    middle, target = nearness.astype("float64").mean(), wanted.mean()
    spread = float(((nearness - middle) ** 2).mean())
    scale = float(((nearness - middle) * (wanted - target)).mean()) / spread if spread > 0 else 0.0
    fitted = (nearness - middle) * scale + target
    guess = 1 / np.maximum(fitted, 1 / real.max()) if larger == "near" else np.maximum(-fitted, real.min())
    ratio = np.maximum(guess / real, real / guess)
    return float((ratio < 1.25).mean()), float((np.abs(guess - real) / real).mean())


def _measured(file: Path) -> tuple[Any, Any]:
    real: Any = np.squeeze(np.load(file, allow_pickle=False))
    mask = file.with_name(file.name.removesuffix(DISTANCES) + KNOWN)
    known: Any = np.isfinite(real) & (real > 0)
    if mask.is_file():
        known &= np.squeeze(np.load(mask, allow_pickle=False)) > 0
    if real.ndim != 2 or not known.any():
        raise LabelError(f"{file}: expected distances [height, width], some above 0")
    return real, known


def _how(manifest: ModelManifest) -> DepthOutput:
    if manifest.depth is None:
        raise ValueError(f"{manifest.name}: no section 'depth'")
    return manifest.depth


def _nearness(manifest: ModelManifest, outputs: Outputs, size: tuple[int, int]) -> Any:
    letterbox = manifest.preprocessing.resize == "letterbox"
    return read_nearness(outputs[0], _how(manifest).larger, size, manifest.input.shape, letterbox)
