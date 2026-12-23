# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

from gemlift import agreement
from gemlift.agreement import Agreement, AgreementError, compare
from gemlift.cli import app

CPU = np.array([[0.0, 9.0, 1.0, 2.0, 3.0, 4.0, 5.0]])
SECOND = np.array([[0.0, 8.0, 1.0, 2.0, 3.0, 4.0, 9.0]])


def test_compare() -> None:
    assert compare([CPU] * 4, [CPU, SECOND, -CPU, np.ones((1, 7))]) == Agreement(4, 1, 2)


def test_only_scores_per_class() -> None:
    boxes = np.zeros((7, 5))
    with pytest.raises(AgreementError, match="classification"):
        compare([boxes], [boxes])


def test_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(_: Path, images: list[Path], out: Path, place: str, __: Path) -> dict[str, Any]:
        out.mkdir()
        for index, image in enumerate(images):
            wrong = place == "emulation" and index == 1
            np.save(out / f"{index:04d}-{image.stem}.0.npy", SECOND if wrong else CPU)
        return {}

    monkeypatch.setattr(agreement, "run_on_pc", fake)
    command = ["agreement", "artifacts/x/y", "--images", str(tmp_path)]
    empty = CliRunner().invoke(app, command)
    assert empty.exit_code == 1
    assert "no images" in empty.output
    for name in "ab":
        (tmp_path / f"{name}.jpg").touch()
    done = CliRunner().invoke(app, command)
    assert done.exit_code == 0, done.output
    assert "same best class: 1\n" in done.output
    assert "best five: 2\nnote: under 100" in done.output
