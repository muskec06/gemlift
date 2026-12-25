# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""One answer for the whole image: a score per class."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gemlift.accuracy import LabelError
from gemlift.apps import classify
from gemlift.classes import Guess, best_classes, read_labels
from gemlift.model.fetch import fetched_file
from gemlift.model.manifest import ClassificationOutput, LabelFile, ModelManifest
from gemlift.tasks.base import Application, Labelled, Outputs
from gemlift.top import top_scores, true_classes


class Classification:
    section = "classification"

    def class_names(self, manifest: ModelManifest, models_dir: Path) -> list[str]:
        return read_labels(_label_text(manifest, models_dir))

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
        return classify.answer_text(best_classes(outputs[0], _how(manifest).output == "logits", names))

    def read_labels(self, manifest: ModelManifest, source: Path, images: list[Path], models_dir: Path) -> list[int]:
        return true_classes(images, source, _label_text(manifest, models_dir))

    def score(self, test: Labelled, outputs: Iterable[Outputs]) -> dict[str, float]:
        truths: list[int] = test.truth
        guesses: list[list[Guess]] = []
        for (arrays,) in outputs:
            guesses.append(best_classes(arrays, True, []))
            if (count := int(arrays[0].size)) <= max(truths):
                raise LabelError(f"a folder stands for class {max(truths)}, the model knows 0 to {count - 1}")
        return top_scores(guesses, truths)

    def application(self, manifest: ModelManifest, models_dir: Path) -> Application:
        settings = {"logits": _how(manifest).output == "logits", "classes": self.class_names(manifest, models_dir)}
        return Application("classify", "Says what is on images", settings, ("classes.py",), video=False)

    def output_kind(self, manifest: ModelManifest) -> None:
        return None

    def label_source(self, manifest: ModelManifest) -> LabelFile | None:
        return _how(manifest).labels


def _how(manifest: ModelManifest) -> ClassificationOutput:
    if manifest.classification is None:
        raise ValueError(f"{manifest.name}: no section 'classification'")
    return manifest.classification


def _label_text(manifest: ModelManifest, models_dir: Path) -> str:
    """Content of the label file; "" if there is none."""
    labels = _how(manifest).labels
    return fetched_file(manifest, labels, models_dir).read_text(encoding="utf-8") if labels else ""
