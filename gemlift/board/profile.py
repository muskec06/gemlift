# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Profile schema and loader for boards/<id>/profile.yaml."""

from pathlib import Path
from typing import Literal

from pydantic import Field

from gemlift.onboard.profile import PROFILE_NAME, boards_dir
from gemlift.schema import SchemaError, Strict, load_yaml

BOARD_ID_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"

ProfileError = SchemaError


class Accelerator(Strict):
    backend: Literal["tidl"]
    device: str


class ReferenceEnv(Strict):
    os: str
    python: str
    edgeai_sdk: str


class SshDefaults(Strict):
    user: str
    host_hint: str | None = None


class Checks(Strict):
    """What `doctor` looks for on this board."""

    model_contains: str
    sdk_package: str
    packages: tuple[str, ...] = ()
    env_file: str
    image_file: str | None = None
    """Text file in which the image writes its version."""
    libraries: tuple[str, ...] = ()
    firmware: tuple[str, ...] = ()
    access_paths: tuple[str, ...] = ()


class ReferenceModel(Strict):
    """A compiled model that comes with the board's packages; see gemlift/onboard/reference.py."""

    name: str
    model: str
    compiled: str
    input_name: str
    input_dtype: Literal["float32", "uint8", "int8"]
    input_shape: tuple[int, ...] = Field(min_length=1)
    accelerated_parts: int = Field(gt=0)


class BoardProfile(Strict):
    id: str = Field(pattern=BOARD_ID_PATTERN)
    name: str
    default: bool = False
    """Assumed where no board is recognised, e.g. on a PC. One profile has it."""
    soc: str
    cpu: str
    accelerator: Accelerator
    ram_gb: float = Field(gt=0)
    reference_env: ReferenceEnv
    ssh: SshDefaults | None = None
    checks: Checks
    reference_model: ReferenceModel | None = None
    confirm: tuple[str, ...] = ()
    """Fields that are documented but not yet measured on the board."""


def load_profile_file(path: Path) -> BoardProfile:
    profile = load_yaml(path, BoardProfile)
    if profile.id != path.parent.name:
        raise ProfileError(path, [f"id: '{profile.id}' does not match the folder name '{path.parent.name}'"])
    return profile


def list_profiles(root: Path | None = None) -> list[BoardProfile]:
    """All profiles, sorted by id."""
    base = root or boards_dir()
    return [load_profile_file(path) for path in sorted(base.glob(f"*/{PROFILE_NAME}"))]


def load_profile(board_id: str, root: Path | None = None) -> BoardProfile:
    base = root or boards_dir()
    known = sorted(path.parent.name for path in base.glob(f"*/{PROFILE_NAME}"))
    if board_id not in known:
        reason = f"id: unknown board '{board_id}' (known: {', '.join(known) or 'none'})"
        raise ProfileError(base / board_id / PROFILE_NAME, [reason])
    return load_profile_file(base / board_id / PROFILE_NAME)
