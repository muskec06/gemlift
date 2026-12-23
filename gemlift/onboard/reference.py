# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""The compiled model that comes with the board's own packages, as a gemlift artifact.

If it runs and a model compiled with gemlift does not, the fault is in the
compile; if neither runs, it is in the setup of the board (D-047).
"""

import hashlib
from pathlib import Path

from gemlift.onboard.artifact import write_record
from gemlift.onboard.profile import PROFILE_NAME, boards_dir, list_at, read_profile, text_at

SECTION = "reference_model"
NAME = "vendor"


def stage(board: str, work: Path, root: Path = Path("/")) -> "Path | None":
    """Folder in `work` with links to the files and a record; None if the board has no such model."""
    profile = read_profile(boards_dir() / board / PROFILE_NAME)
    if not text_at(profile, SECTION, "model"):
        return None
    model = root / text_at(profile, SECTION, "model").lstrip("/")
    compiled = root / text_at(profile, SECTION, "compiled").lstrip("/")
    if not model.is_file() or not compiled.is_dir():
        return None
    name = text_at(profile, SECTION, "name")
    folder = work / name / NAME
    parts = folder / text_at(profile, "accelerator", "backend")
    parts.mkdir(parents=True)
    (folder / "model.onnx").symlink_to(model.resolve())
    for path in sorted(compiled.iterdir()):
        if path.is_file():
            (parts / path.name).symlink_to(path.resolve())
    record = {
        "name": name,
        "key": NAME,
        "board": board,
        "sdk": text_at(profile, "reference_env", "edgeai_sdk"),
        "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
        "input": {
            "name": text_at(profile, SECTION, "input_name"),
            "dtype": text_at(profile, SECTION, "input_dtype"),
            "shape": [int(size) for size in list_at(profile, SECTION, "input_shape")],
        },
        "result": {"subgraphs": int(text_at(profile, SECTION, "accelerated_parts"))},
    }
    write_record(folder, record)
    return folder
