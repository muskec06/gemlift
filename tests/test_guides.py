# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""The guides: same commands in both languages, and every gemlift command and option in them exists."""

import re
import shlex
from pathlib import Path
from typing import Any

import pytest
import typer

from gemlift.cli import app

DOCS = Path(__file__).resolve().parent.parent / "docs"
PAIRS = [(path, DOCS / "tr" / path.name) for path in sorted((DOCS / "en").glob("*.md"))]
PAIRS.append((DOCS / "board-setup.md", DOCS / "tr" / "board-setup.md"))


def blocks(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    return [
        re.sub(r"^ +", "", block, flags=re.M) for block in re.findall(r"^ *```bash\n(.*?)^ *```", text, re.S | re.M)
    ]


def test_every_guide_has_a_translation() -> None:
    assert {turkish.name for _, turkish in PAIRS} == {path.name for path in (DOCS / "tr").glob("*.md")}


@pytest.mark.parametrize(("english", "turkish"), PAIRS, ids=lambda path: path.stem)
def test_same_commands_and_sections(english: Path, turkish: Path) -> None:
    assert blocks(english) == blocks(turkish)
    levels = [re.findall(r"^(#+) ", path.read_text(encoding="utf-8"), re.M) for path in (english, turkish)]
    assert levels[0] == levels[1]


@pytest.mark.parametrize("path", [english for english, _ in PAIRS], ids=lambda path: path.stem)
def test_commands_exist(path: Path) -> None:
    for line in "\n".join(blocks(path)).splitlines():
        for part in line.split("&&"):
            words = shlex.split(part)
            if words[:3] != ["uv", "run", "gemlift"]:
                continue
            command: Any = typer.main.get_command(app)
            rest = words[3:]
            while hasattr(command, "commands"):
                command = command.commands[rest.pop(0)]
            options = {name for parameter in command.params for name in parameter.opts}
            assert {word for word in rest if word.startswith("--")} <= options, line


@pytest.mark.parametrize(
    "path", [path for pair in PAIRS for path in pair], ids=lambda path: f"{path.parent.name}-{path.stem}"
)
def test_links_lead_somewhere(path: Path) -> None:
    for link in re.findall(r"\]\((?!https?:)([^)#]+)", path.read_text(encoding="utf-8")):
        assert (path.parent / link).exists(), link
