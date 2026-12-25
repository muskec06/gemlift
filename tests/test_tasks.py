# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Every kind of model is complete: section, example, application."""

from pathlib import Path

import pytest

from gemlift.model.manifest import ModelManifest, load_manifest
from gemlift.tasks import TASKS, find_task, task_of

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = {path.parent.name: load_manifest(path) for path in sorted(ROOT.glob("examples/*/gemlift.yaml"))}


@pytest.mark.parametrize("task", TASKS, ids=lambda task: task.section)
def test_every_kind_has_a_section_and_an_example(task: object) -> None:
    section = getattr(task, "section")  # noqa: B009
    assert section in ModelManifest.model_fields
    assert [name for name, manifest in EXAMPLES.items() if find_task(manifest) is task]


@pytest.mark.parametrize("name", EXAMPLES)
def test_every_example_has_an_application(name: str) -> None:
    manifest = EXAMPLES[name]
    if manifest.classification:  # its label file is a download
        section = manifest.classification.model_copy(update={"labels": None})
        manifest = manifest.model_copy(update={"classification": section})
    app = task_of(manifest).application(manifest, ROOT / "models")
    for file in (f"apps/{app.module}.py", *app.files):
        assert (ROOT / "gemlift" / file).is_file()


def test_a_manifest_without_a_section() -> None:
    manifest = EXAMPLES["yolox-nano"].model_copy(update={"detection": None})
    assert find_task(manifest) is None
    with pytest.raises(ValueError, match="needs one of the sections detection, classification, segmentation"):
        task_of(manifest)
