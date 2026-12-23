# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from gemlift.baseline import Baseline, CompareError, compare
from gemlift.cli import app
from gemlift.report import Measurement, Report, write_report


def report(latency: float = 10.0, accuracy: float = 0.4, **changes: Any) -> Report:
    values = (("latency_median", latency, "ms"), ("latency_max", latency * 2, "ms"), ("map_50", accuracy, "ratio"))
    base: dict[str, Any] = {
        "model": "small",
        "artifact_key": "abc",
        "model_sha256": "0",
        "board": "t3-gem-o1",
        "versions": {"sdk": "11.0-3"},
        "runtime": "r",
        "user": "root",
        "ran_on": "accelerator",
        "commit": None,
        "input": "random",
        "measurements": tuple(Measurement(metric=m, value=v, unit=u, samples=5) for m, v, u in values),
    }
    return Report(**{**base, **changes})


BASELINE = Baseline(tolerance={"latency_median": 0.05, "map_50": 0.02}, report=report())


@pytest.mark.parametrize(
    ("latency", "accuracy", "expected"),
    [
        (10.5, 0.392, ["ok", "info", "ok"]),  # just allowed
        (10.6, 0.4, ["worse", "info", "ok"]),
        (10.0, 0.39, ["ok", "info", "worse"]),
        (1.0, 0.9, ["ok", "info", "ok"]),  # better is never a failure
    ],
)
def test_worse_in_the_right_direction(latency: float, accuracy: float, expected: list[str]) -> None:
    assert [row.status for row in compare(report(latency, accuracy), BASELINE)] == expected


def test_missing_metric_is_a_failure() -> None:
    fewer = report(measurements=report().measurements[:1])
    assert [row.status for row in compare(fewer, BASELINE)] == ["ok", "info", "missing"]


@pytest.mark.parametrize("change", [{"ran_on": "cpu"}, {"board": None}, {"model_sha256": "1"}, {"input": "f"}])
def test_different_things_are_not_compared(change: dict[str, Any]) -> None:
    with pytest.raises(CompareError, match=f"not comparable: {next(iter(change))} was"):
        compare(report(**change), BASELINE)


def test_cli(tmp_path: Path) -> None:
    def call(new: Path, *more: str) -> tuple[int, str]:
        result = CliRunner().invoke(app, ["compare", str(new), str(tmp_path / "b.yaml"), *more])
        return result.exit_code, result.output

    first = write_report(report(), tmp_path)
    assert call(first, "--create")[0] == 0
    assert "exists" in call(first, "--create")[1]
    code, output = call(first)
    assert (code, output.splitlines()[-1]) == (0, "compare: OK")
    (tmp_path / "new").mkdir()
    code, output = call(write_report(report(12.0, versions={"sdk": "11.0-4"}), tmp_path / "new"))
    assert (code, output.splitlines()[-1]) == (1, "compare: FAIL")
    assert "note: sdk changed from 11.0-3 to 11.0-4" in output
    assert "+20.0%" in output
