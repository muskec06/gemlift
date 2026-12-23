# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy
import pytest

from gemlift.backends.tidl.board_runtime import accelerator_ms, node_runs
from gemlift.onboard import run
from gemlift.onboard.artifact import write_record


@pytest.mark.parametrize(
    ("parts", "nodes", "on_board", "expected"),
    [
        ([{"0": 1.0, "1": 2.0}] * 2, {"accelerator": 4, "cpu": 0}, True, "accelerator"),
        ([{"0": 1.0, "1": 2.0}], {"accelerator": 2, "cpu": 9}, True, "accelerator+cpu"),
        ([{"0": 1.0, "1": 2.0}], {"accelerator": 2, "cpu": 0}, False, "emulation"),
        ([{}], {"accelerator": 0, "cpu": 300}, True, "cpu"),
        ([{}], {"accelerator": 0, "cpu": 300}, False, "cpu"),
    ],
)
def test_placement(parts: list[dict[str, float]], nodes: dict[str, int], on_board: bool, expected: str) -> None:
    assert run.placement(2, parts, nodes, on_board) == expected


@pytest.mark.parametrize(
    ("parts", "calls"),
    [
        ([{"0": 1.0}], 1),  # one part of two
        ([{"0": 1.0, "1": 0.0}], 2),  # no time spent on the accelerator
        ([{"0": 1.0, "1": 1.0}, {}], 2),  # only in the first run
        ([{"0": 1.0, "1": 1.0}], 0),  # timestamps without calls
        ([{}], 2),  # calls without timestamps
    ],
)
def test_contradicting_records_are_an_error(parts: list[dict[str, float]], calls: int) -> None:
    with pytest.raises(RuntimeError, match="compiled for 2 accelerated parts"):
        run.placement(2, parts, {"accelerator": calls, "cpu": 0}, True)


def test_vendor_records() -> None:
    stamps = {"ts:run_start": 1, "ts:subgraph_a_proc_start": 1_000_000, "ts:subgraph_a_proc_end": 3_500_000}
    assert accelerator_ms({**stamps, "ts:subgraph_a_copy_in_start": 5}) == {"a": 2.5}
    kernel = {"cat": "Node", "name": "x_kernel_time"}
    events = [
        {**kernel, "args": {"provider": "TIDLExecutionProvider"}},
        {**kernel, "args": {"provider": "CPUExecutionProvider"}},
        {"cat": "Node", "name": "x_fence_before", "args": {}},
        {"cat": "Session", "name": "model_run"},
    ]
    assert node_runs(events) == {"accelerator": 1, "cpu": 1}


@pytest.fixture
def model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A folder with one accelerated part, and a stand-in for the vendor runtime that doubles its input."""

    class Session:
        version, outputs = "Fake 1", ("y",)

        def __init__(self, *_: Path) -> None:
            self.calls = 0

        def run(self, inputs: dict[str, Any]) -> tuple[list[Any], dict[str, float]]:
            self.calls += 1
            return [inputs["x"] * 2], {"0": 1.5}

        def close(self) -> dict[str, int]:
            return {"accelerator": self.calls, "cpu": 0}

    monkeypatch.setitem(sys.modules, "backend_runtime", SimpleNamespace(Session=Session))
    folder = tmp_path / "model"
    folder.mkdir()
    record = {"name": "small", "key": "abc", "board": "t3-gem-o1", "sdk": "11.0", "model_sha256": "0"}
    spec = {"name": "x", "shape": [1, 2], "dtype": "float32"}
    write_record(folder, {**record, "input": spec, "result": {"subgraphs": 1}})
    (tmp_path / "in").mkdir()
    (tmp_path / "out").mkdir()
    return folder


def call(model: Path, root: Path, *more: str) -> int:
    return run.main([str(model), "--out", str(model.parent / "out"), "--root", str(root), *more])


def test_input_files(model: Path, board: Path) -> None:
    for name in ("b", "a"):
        numpy.save(model.parent / "in" / f"{name}.npy", numpy.ones((1, 2), dtype="float32"))
    assert call(model, board, "--inputs", str(model.parent / "in")) == 0
    out = model.parent / "out"
    assert numpy.load(out / "a.0.npy").tolist() == [[2.0, 2.0]]
    record = json.loads((out / "run.json").read_text())
    assert (record["ran_on"], record["runs"], record["board"]) == ("accelerator", 2, "t3-gem-o1")


def test_a_pc_run_is_never_accelerator(model: Path, tmp_path: Path) -> None:
    assert call(model, tmp_path) == 0
    record = json.loads((tmp_path / "out" / "run.json").read_text())
    assert (record["ran_on"], record["board"], record["input"]) == ("emulation", None, "random")


def test_problems_have_a_reason(model: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inputs = tmp_path / "in"
    assert call(model, tmp_path, "--inputs", str(inputs)) == 1
    assert "no .npy files" in capsys.readouterr().err
    numpy.save(inputs / "a.npy", numpy.ones((1, 3), dtype="float32"))
    assert call(model, tmp_path, "--inputs", str(inputs)) == 1
    assert "the model takes" in capsys.readouterr().err
    (model / "extra").write_text("x")
    assert call(model, tmp_path) == 1
    assert "extra not listed" in capsys.readouterr().err
    assert not (tmp_path / "out" / "run.json").exists()
