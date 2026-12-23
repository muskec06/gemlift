# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import json
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from gemlift.board import ProfileError, list_profiles, load_profile, load_profile_file
from gemlift.cli import app
from gemlift.onboard.doctor import default_board, detect_board
from gemlift.onboard.profile import boards_dir

runner = CliRunner()


def write_profile(root: Path, folder: str = "t3-gem-o1", **changes: object) -> Path:
    data = yaml.safe_load((boards_dir() / "t3-gem-o1" / "profile.yaml").read_text(encoding="utf-8"))
    for key, value in changes.items():
        if value is None:
            del data[key]
        else:
            data[key] = value
    path = root / folder / "profile.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_shipped_profile_is_valid() -> None:
    profile = load_profile("t3-gem-o1")
    assert profile.accelerator.backend == "tidl"
    assert profile.reference_env.edgeai_sdk == "11.0"


def test_missing_field_names_file_and_field(tmp_path: Path) -> None:
    path = write_profile(tmp_path, soc=None)
    with pytest.raises(ProfileError) as info:
        load_profile_file(path)
    assert str(path) in str(info.value)
    assert info.value.problems == ["soc: Field required"]


def test_unknown_backend(tmp_path: Path) -> None:
    path = write_profile(tmp_path, accelerator={"backend": "cuda", "device": "x"})
    with pytest.raises(ProfileError, match=r"accelerator\.backend: .*'tidl'"):
        load_profile_file(path)


def test_id_must_match_folder(tmp_path: Path) -> None:
    with pytest.raises(ProfileError, match="does not match the folder name 'other'"):
        load_profile_file(write_profile(tmp_path, folder="other"))


@pytest.mark.parametrize("text", ["", "- a\n", "a: [\n"])
def test_not_a_mapping(tmp_path: Path, text: str) -> None:
    path = tmp_path / "profile.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ProfileError, match=r"\(file\): "):
        load_profile_file(path)


def test_list_is_sorted(tmp_path: Path) -> None:
    write_profile(tmp_path, folder="b", id="b")
    write_profile(tmp_path, folder="a", id="a")
    assert [p.id for p in list_profiles(tmp_path)] == ["a", "b"]


def test_cli_list_and_show() -> None:
    assert "t3-gem-o1  T3 Gemstone O1" in runner.invoke(app, ["board", "list"]).output
    text = runner.invoke(app, ["board", "show", "t3-gem-o1"])
    assert text.exit_code == 0
    assert "Edge AI SDK 11.0" in text.output
    data = json.loads(runner.invoke(app, ["board", "show", "t3-gem-o1", "--json"]).output)
    assert data["id"] == "t3-gem-o1"


def test_cli_unknown_board() -> None:
    result = runner.invoke(app, ["board", "show", "nope"])
    assert result.exit_code == 1
    assert "unknown board 'nope' (known: beagley-ai, t3-gem-o1)" in result.output


def test_one_default_board() -> None:
    assert [profile.id for profile in list_profiles() if profile.default] == ["t3-gem-o1"]
    assert default_board() == "t3-gem-o1"


def test_boards_are_told_apart(tmp_path: Path) -> None:
    """Device tree models as in the kernel packages of T3's apt repository."""
    tree = tmp_path / "proc" / "device-tree"
    tree.mkdir(parents=True)
    for model, board in (("T3 Gemstone O1 Obsidian", "t3-gem-o1"), ("BeagleBoard.org BeagleY-AI", "beagley-ai")):
        (tree / "model").write_text(model + "\0")
        assert detect_board(tmp_path) == board
