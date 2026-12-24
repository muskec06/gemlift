# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Compile a manifest's model into artifacts/<name>/<key>/."""

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, NamedTuple

from gemlift import __version__
from gemlift.backends import Backend, CompileRequest, ToolchainError, get_backend
from gemlift.board import load_profile
from gemlift.model import ModelManifest
from gemlift.model.fetch import fetched_file, fetched_model
from gemlift.model.images import digest
from gemlift.onboard.artifact import ArtifactError, make_key, read_record, write_record


class Compiled(NamedTuple):
    folder: Path
    record: dict[str, Any]
    reused: bool


def compile_manifest(
    manifest: ModelManifest,
    images: list[Path],
    random_calibration: int,
    models_dir: Path,
    vendor_dir: Path,
    artifacts_dir: Path,
    started: Callable[[Path], None] = lambda log: None,
) -> Compiled:
    """Reuse a verified artifact made from the same inputs, else compile.

    Calibrates with `images`, or with random inputs when there are none.
    `started` gets the log file when there is something to compile.
    """
    backend: Backend = get_backend(load_profile(manifest.target.board).accelerator.backend)
    vendor = backend.vendor().list
    if manifest.target.sdk not in vendor.sdk:
        raise ToolchainError(
            f"{vendor.backend} tools {vendor.release} compile for SDK {', '.join(vendor.sdk)}, "
            f"not {manifest.target.sdk}"
        )
    request = CompileRequest(
        model=fetched_model(manifest, models_dir),
        input=manifest.input,
        preprocessing=manifest.preprocessing,
        random_calibration=0 if images else random_calibration,
        images=tuple(images),
        options=manifest.compile.options,
        files={name: fetched_file(manifest, file, models_dir) for name, file in manifest.compile.files.items()},
        box_limits=manifest.detection.accelerator if manifest.detection else None,
        cpu_from=manifest.compile.cpu_from,
        output=_output_kind(manifest),
    )
    toolchain = backend.compile_key(request)
    inputs = {
        "model_sha256": manifest.source.sha256,
        "target": manifest.target.model_dump(),
        "input": manifest.input.model_dump(mode="json"),
        "preprocessing": manifest.preprocessing.model_dump(mode="json"),
        "compile_files": {name: file.sha256 for name, file in manifest.compile.files.items()},
        "calibration": f"images:{len(images)}:{digest(images)}" if images else f"random:{random_calibration}",
        "toolchain": toolchain,
    }
    key = make_key(inputs)
    folder = artifacts_dir / manifest.name / key
    if folder.exists():
        try:
            return Compiled(folder, read_record(folder, manifest.target.board, manifest.target.sdk), reused=True)
        except ArtifactError:
            shutil.rmtree(folder)  # damaged: gemlift's own output, rebuilt from the same inputs

    work = folder.with_name(f"{key}.part")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    log = folder.with_name(f"{key}.log")
    started(log)
    result = backend.compile(request, work, vendor_dir, log)
    record = {
        **inputs,
        "name": manifest.name,
        "key": key,
        "board": manifest.target.board,
        "sdk": manifest.target.sdk,
        "source": manifest.source.model_dump(),
        "result": result.model_dump(mode="json"),
        "gemlift": {"version": __version__, "commit": current_commit()},
    }
    write_record(work, record)
    work.rename(folder)
    return Compiled(folder, read_record(folder), reused=False)


def _output_kind(manifest: ModelManifest) -> Literal["boxes_points", "class_map"] | None:
    if manifest.segmentation:
        return "class_map"
    return "boxes_points" if manifest.detection and manifest.detection.points else None


def current_commit() -> str | None:
    """Commit of the gemlift checkout, "-modified" when it has local changes; None when installed."""
    root = Path(__file__).resolve().parent.parent
    if not (root / ".git").exists():
        return None
    command = ["git", "describe", "--always", "--exclude", "*", "--dirty=-modified"]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    return done.stdout.strip() or None
