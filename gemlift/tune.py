# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Try the backend's settings on a model and compare how well each keeps the CPU's answers."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NamedTuple

from gemlift.agreement import measure_agreement
from gemlift.backends import CompileResult, ToolchainError, get_backend
from gemlift.board import load_profile
from gemlift.compile import compile_manifest
from gemlift.model import ModelManifest

CLOSE = 0.02
"""Scores this near count as equal; the faster setting wins."""


class Trial(NamedTuple):
    name: str
    options: dict[str, str | int | float]
    """All compile options of the manifest for this setting."""
    score: float | None
    """0 to 1, comparable between settings of one model only. None: did not compile or has no measure."""
    text: str


def try_settings(
    manifest: ModelManifest,
    calibration: list[Path],
    counted: list[Path],
    models_dir: Path,
    vendor_dir: Path,
    artifacts_dir: Path,
    started: Callable[[Path], None],
) -> Iterator[Trial]:
    """One trial per setting, the fastest first. `counted`: images to count a classifier's answers on."""
    settings = get_backend(load_profile(manifest.target.board).accelerator.backend).settings_to_try
    varied = {key for options in settings.values() for key in options}
    fixed = {key: value for key, value in manifest.compile.options.items() if key not in varied}
    for name, setting in settings.items():
        options = {**fixed, **setting}
        variant = manifest.model_copy(update={"compile": manifest.compile.model_copy(update={"options": options})})
        try:
            done = compile_manifest(variant, calibration, 0, models_dir, vendor_dir, artifacts_dir, started)
        except ToolchainError as exc:
            yield Trial(name, options, None, f"did not compile: {exc}")
            continue
        result = CompileResult.model_validate(done.record["result"])
        if counted:
            kept = measure_agreement(done.folder, counted, vendor_dir)
            score, text = kept.best / kept.images, f"same best class in {kept.best} of {kept.images} images"
        else:
            score, text = judge(result)
        yield Trial(name, options, score, f"{text}, {result.offloaded} of {result.nodes} nodes, {done.folder}")


def judge(result: CompileResult) -> tuple[float | None, str]:
    """From what `compile` measured on a few calibration images."""
    if boxes := result.detections:
        found, total = boxes.cpu_found + boxes.emulated_found, boxes.cpu + boxes.emulated
        text = f"{boxes.cpu_found} of {boxes.cpu} CPU boxes kept, {boxes.emulated - boxes.emulated_found} extra"
        return (found / total if total else None), text
    values = [output.correlation for output in result.emulation]
    known = [value for value in values if value is not None]
    if not known or len(known) < len(values):
        return None, "correlation unknown"
    return max(0.0, min(known)), f"lowest correlation {min(known)}"


def choose(trials: list[Trial]) -> Trial | None:
    """The first trial whose score is close to the best one."""
    scores = [trial.score for trial in trials if trial.score is not None]
    if not scores:
        return None
    return next(trial for trial in trials if trial.score is not None and trial.score >= max(scores) - CLOSE)
