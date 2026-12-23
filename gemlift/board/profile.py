# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Profile schema and loader for boards/<id>/profile.yaml."""

from pathlib import Path
from typing import Literal

from pydantic import Field

from gemlift.schema import SchemaError, Strict, load_yaml

PROFILE_NAME = "profile.yaml"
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
    libraries: tuple[str, ...] = ()
    firmware: tuple[str, ...] = ()
    access_paths: tuple[str, ...] = ()


class BoardProfile(Strict):
    id: str = Field(pattern=BOARD_ID_PATTERN)
    name: str
    soc: str
    cpu: str
    accelerator: Accelerator
    ram_gb: float = Field(gt=0)
    reference_env: ReferenceEnv
    ssh: SshDefaults | None = None
    checks: Checks
    confirm: tuple[str, ...] = ()
    """Fields that are documented but not yet measured on the board."""


def boards_dir() -> Path:
    """boards/ of the repo checkout, else the copy inside the installed package."""
    package = Path(__file__).resolve().parent.parent
    repo = package.parent / "boards"
    if (package.parent / "pyproject.toml").is_file() and repo.is_dir():
        return repo
    return package / "_boards"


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
