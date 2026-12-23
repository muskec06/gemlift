# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from typer.testing import CliRunner

from gemlift import __version__
from gemlift.cli import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_doctor_runs_on_a_pc() -> None:
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
