# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Compiled model folder: artifacts/<name>/<key>/ with artifact.json.

artifact.json says what the files were made from and lists every file with its
SHA256. The PC writes it, the board checks it before use.
"""

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

RECORD = "artifact.json"
FORMAT = 1
KEY_LENGTH = 16


class ArtifactError(Exception):
    """The folder is incomplete, changed, or made for something else."""


def make_key(inputs: Mapping[str, Any]) -> str:
    """Same inputs, same key, in any order. `inputs` holds everything that changes the output."""
    text = json.dumps({"format": FORMAT, **inputs}, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:KEY_LENGTH]


def write_record(folder: Path, record: Mapping[str, Any]) -> None:
    """Seal the folder. Must be the last write: without artifact.json a folder is not an artifact."""
    for name in ("name", "key", "board", "sdk"):
        if not isinstance(record.get(name), str):
            raise ValueError(f"artifact record needs '{name}'")
    full = {"format": FORMAT, **record, "files": _hashes(folder)}
    partial = folder.parent / f"{folder.name}.{RECORD}.part"
    partial.write_text(json.dumps(full, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    partial.replace(folder / RECORD)


def read_record(folder: Path, board: "str | None" = None, sdk: "str | None" = None) -> "dict[str, Any]":
    """Check every file, and the target if given; return artifact.json's content."""
    path = folder / RECORD
    try:
        checked: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ArtifactError(f"{path}: {exc.strerror}; not a finished artifact") from exc
    except ValueError as exc:
        raise ArtifactError(f"{path}: not valid JSON") from exc
    if type(checked) is not dict or checked.get("format") != FORMAT or type(checked.get("files")) is not dict:
        raise ArtifactError(f"{path}: not an artifact record of format {FORMAT}")
    for name, wanted in (("board", board), ("sdk", sdk)):
        if wanted is not None and checked.get(name) != wanted:
            raise ArtifactError(f"{folder}: made for {name} {checked.get(name)}, this is {wanted}; compile it again")
    listed: dict[str, str] = checked["files"]
    actual = _hashes(folder)
    problems = [f"{name} missing" for name in sorted(set(listed) - set(actual))]
    problems += [f"{name} not listed" for name in sorted(set(actual) - set(listed))]
    problems += [f"{name} changed" for name in sorted(actual) if name in listed and listed[name] != actual[name]]
    if problems:
        raise ArtifactError(f"{folder}: {', '.join(problems)}")
    return checked


def _hashes(folder: Path) -> "dict[str, str]":
    files = sorted(path for path in folder.rglob("*") if path.is_file() and path != folder / RECORD)
    return {path.relative_to(folder).as_posix(): _sha256(path) for path in files}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
