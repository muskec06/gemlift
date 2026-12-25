# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Images that look different from good ones, by the features of a network trained for something else."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any, NoReturn

from gemlift import oddness
from gemlift.accuracy import LabelError
from gemlift.model.manifest import AnomalyOutput, ModelManifest
from gemlift.tasks.base import Application, Labelled, Outputs

GOOD = "good"


class Anomaly:
    section = "anomaly"

    def class_names(self, manifest: ModelManifest, models_dir: Path) -> list[str]:
        self._no_single_image(manifest)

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
        self._no_single_image(manifest)

    def _no_single_image(self, manifest: ModelManifest) -> NoReturn:
        raise ValueError(f"{manifest.name} compares images with good ones: use 'accuracy' or the package")

    def read_labels(self, manifest: ModelManifest, source: Path, images: list[Path], models_dir: Path) -> list[bool]:
        """Is it good? By the folder in `source`."""
        if not source.is_dir() or any(image.parent.parent != source for image in images):
            raise LabelError(f"{source}: needs a folder with the folder '{GOOD}' and others for the odd ones")
        truth = [image.parent.name == GOOD for image in images]
        if sum(truth) < 2 * oddness.FEWEST or all(truth):
            raise LabelError(f"{source}: needs {2 * oddness.FEWEST} images in '{GOOD}' and at least one odd one")
        return truth

    def score(self, test: Labelled, outputs: Iterable[Outputs]) -> dict[str, float]:
        """Learns from every second good image and tests with the others."""
        good: list[Any] = []
        odd: list[Any] = []
        for is_good, (arrays,) in zip(test.truth, outputs, strict=True):
            (good if is_good else odd).append(oddness.describe(arrays))
        known, _ = oddness.learn(good[::2], _how(test.manifest).false_alarms)
        fine, strange = ([known.oddness(row) for row in rows] for rows in (good[1::2], odd))
        order = sum((s > f) + (s == f) / 2 for s in strange for f in fine)
        return {
            "auroc": order / (len(strange) * len(fine)),
            "odd_found": sum(value > 1 for value in strange) / len(strange),
            "false_alarms": sum(value > 1 for value in fine) / len(fine),
        }

    def application(self, manifest: ModelManifest, models_dir: Path) -> Application:
        settings = _how(manifest).model_dump(mode="json")
        return Application(
            "odd", "Says which images look different from good ones", settings, ("kinds.py", "oddness.py")
        )

    def output_kind(self, manifest: ModelManifest) -> None:
        return None

    def label_source(self, manifest: ModelManifest) -> None:
        return None


def _how(manifest: ModelManifest) -> AnomalyOutput:
    if manifest.anomaly is None:
        raise ValueError(f"{manifest.name}: no section 'anomaly'")
    return manifest.anomaly
