# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Read boards/<id>/profile.yaml without PyYAML, which the board does not have.

Only the subset the profiles use: nested "key: value" mappings, "- item"
lists, full-line comments. Scalars stay strings. Anything else is an error, so
a profile that the PC side accepts and the board would misread fails in tests.
"""

import re
from pathlib import Path
from typing import Union

PROFILE_NAME = "profile.yaml"
Node = Union[str, "list[str]", "dict[str, Node]"]

_LINE = re.compile(r"^(?P<indent> *)(?:- (?P<item>.+)|(?P<key>\w+):(?: +(?P<value>.+))?)$")


def boards_dir() -> Path:
    """boards/ of the repo checkout, else the copy inside the installed package."""
    package = Path(__file__).resolve().parent.parent
    repo = package.parent / "boards"
    if (package.parent / "pyproject.toml").is_file() and repo.is_dir():
        return repo
    return package / "_boards"


def read_profile(path: Path) -> "dict[str, Node]":
    lines: list[tuple[int, int, re.Match[str]]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = raw.rstrip()
        if not text or text.lstrip().startswith("#"):
            continue
        match = _LINE.match(text)
        if match is None:
            raise ValueError(f"{path}:{number}: not supported on the board: {text.strip()}")
        lines.append((number, len(match["indent"]), match))
    node, end = _mapping(path, lines, 0, 0)
    if end != len(lines):
        raise ValueError(f"{path}:{lines[end][0]}: unexpected indentation")
    return node


def text_at(node: "dict[str, Node]", *keys: str) -> str:
    """Nested string value; empty when absent."""
    current: Node = node
    for key in keys:
        current = current.get(key, "") if isinstance(current, dict) else ""
    return current if isinstance(current, str) else ""


def list_at(node: "dict[str, Node]", *keys: str) -> "list[str]":
    """Nested list value; empty when absent."""
    current: Node = node
    for key in keys:
        current = current.get(key, "") if isinstance(current, dict) else ""
    return current if isinstance(current, list) else []


def _mapping(
    path: Path, lines: "list[tuple[int, int, re.Match[str]]]", start: int, indent: int
) -> "tuple[dict[str, Node], int]":
    result: dict[str, Node] = {}
    pos = start
    while pos < len(lines) and lines[pos][1] == indent and lines[pos][2]["key"]:
        number, _, match = lines[pos]
        pos += 1
        if match["value"] is not None:
            result[match["key"]] = _scalar(path, number, match["value"])
        elif pos < len(lines) and lines[pos][1] > indent and lines[pos][2]["item"]:
            items: list[str] = []
            child = lines[pos][1]
            while pos < len(lines) and lines[pos][1] == child and lines[pos][2]["item"]:
                items.append(_scalar(path, lines[pos][0], lines[pos][2]["item"]))
                pos += 1
            result[match["key"]] = items
        elif pos < len(lines) and lines[pos][1] > indent:
            result[match["key"]], pos = _mapping(path, lines, pos, lines[pos][1])
        else:
            raise ValueError(f"{path}:{number}: '{match['key']}' has no value")
    return result, pos


def _scalar(path: Path, number: int, text: str) -> str:
    if len(text) >= 2 and text[0] == text[-1] == '"' and '"' not in text[1:-1] and "\\" not in text:
        return text[1:-1]
    if text[0] in "\"'[{&*!|>%@`#" or " #" in text or ": " in text or text.endswith(":"):
        raise ValueError(f"{path}:{number}: not supported on the board: {text}")
    return text
