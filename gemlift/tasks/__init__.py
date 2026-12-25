# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""The kinds of models gemlift can read, score, draw and package.

A new kind is one module here, one section in gemlift/model/manifest.py, one
application in gemlift/apps and one entry in TASKS.
"""

from gemlift.model.manifest import ModelManifest
from gemlift.tasks.anomaly import Anomaly
from gemlift.tasks.base import Application, Labelled, Task
from gemlift.tasks.classification import Classification
from gemlift.tasks.depth import Depth
from gemlift.tasks.detection import Detection
from gemlift.tasks.segmentation import Segmentation

__all__ = ["TASKS", "Application", "Labelled", "Task", "find_task", "task_of"]

TASKS: tuple[Task, ...] = (Detection(), Classification(), Segmentation(), Depth(), Anomaly())


def find_task(manifest: ModelManifest) -> Task | None:
    """None if the manifest does not say how to read the outputs."""
    return next((task for task in TASKS if getattr(manifest, task.section) is not None), None)


def task_of(manifest: ModelManifest) -> Task:
    if task := find_task(manifest):
        return task
    raise ValueError(f"{manifest.name}: needs one of the sections {', '.join(task.section for task in TASKS)}")
