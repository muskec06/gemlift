# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import shutil
from pathlib import Path

import numpy
import pytest
from PIL import Image
from typer.testing import CliRunner

from gemlift.board import load_profile
from gemlift.cli import app
from gemlift.deploy import DeployError, Remote, deploy
from gemlift.onboard import launch
from gemlift.onboard.artifact import write_record
from gemlift.onboard.board_test import run_models, summary_lines
from gemlift.onboard.reference import stage
from gemlift.remote_run import run_on_board
from gemlift.report import Report, make_report, report_text, timing_measurements, write_report
from tests.conftest import write

REMOTE = Remote("board", "gemstone")
# Stands in for the ONNX Runtime of the board image: one accelerated part, output = 2 x input.
RUNTIME = """
import json, sys
__version__ = "fake"
print("vendor noise")
class SessionOptions: pass
def get_available_providers(): return ["TIDLExecutionProvider", "CPUExecutionProvider"]
class Named: name = "y"
class InferenceSession:
    def __init__(self, model, settings, providers, provider_options):
        self.prefix, self.runs = getattr(settings, "profile_file_prefix", None), 0
    def get_outputs(self): return [Named]
    def run(self, _, inputs):
        self.runs += 1
        return [inputs["x"] * 2]
    def get_TI_benchmark_data(self):
        return {"ts:subgraph_0_proc_start": 1000, "ts:subgraph_0_proc_end": 5000} if ACCELERATED else {}
    def end_profiling(self):
        place = "TIDLExecutionProvider" if ACCELERATED else "CPUExecutionProvider"
        event = {"cat": "Node", "name": "n_kernel_time", "args": {"provider": place}}
        with open(self.prefix + ".json", "w") as file: json.dump([event] * self.runs, file)
        return self.prefix + ".json"
"""


@pytest.fixture
def model(tmp_path: Path, board: Path, home: Path) -> Path:
    install_runtime(board, True)
    folder = tmp_path / "small" / "abc"
    folder.mkdir(parents=True)
    (folder / "model.onnx").write_bytes(b"model")
    record = {"name": "small", "key": "abc", "board": "t3-gem-o1", "sdk": "11.0", "model_sha256": "0"}
    record |= {"input": {"name": "x", "shape": [1, 3, 4, 4], "dtype": "float32"}, "result": {"subgraphs": 1}}
    preprocessing = {"color_order": "RGB", "resize": "stretch", "pad_value": 0, "mean": [0.0] * 3, "scale": [1.0] * 3}
    write_record(folder, {**record, "preprocessing": preprocessing})
    return folder


def install_runtime(board: Path, accelerated: bool) -> None:
    write(board, "runtime/onnxruntime.py", RUNTIME.replace("ACCELERATED", str(accelerated)))
    write(board, "opt/t3-edgeai-env", f"echo SDK: 11_00_00\nexport PYTHONPATH={board}/runtime\n")


def test_images_go_and_outputs_come_back(model: Path, board: Path, home: Path, tmp_path: Path) -> None:
    images = [tmp_path / "a" / "dog.png", tmp_path / "b" / "dog.png"]  # same name twice
    for value, path in enumerate(images, 1):
        path.parent.mkdir()
        Image.new("RGB", (4, 4), (value, value, value)).save(path)
    out = tmp_path / "out"
    record = run_on_board(model, REMOTE, images, out, root=str(board))
    assert (record["ran_on"], record["runs"], record["input"]) == ("accelerator", 2, "files")
    assert record["accelerator_ms"][0] == {"0": 0.004}
    assert numpy.load(out / "0001-dog.0.npy").max() == 4
    assert "vendor noise" in (out / "log.txt").read_text()
    assert sorted(path.name for path in (home / ".gemlift").iterdir()) == ["artifacts", "lib"]


def test_cpu_fallback_is_reported(model: Path, board: Path, tmp_path: Path) -> None:
    install_runtime(board, False)
    assert run_on_board(model, REMOTE, [], tmp_path / "out", root=str(board))["ran_on"] == "cpu"


def test_reason_reaches_the_pc(model: Path, board: Path, tmp_path: Path) -> None:
    write(board, "runtime/onnxruntime.py", "raise OSError('libtidl missing')\n")
    with pytest.raises(DeployError, match="error: OSError: libtidl missing"):
        run_on_board(model, REMOTE, [], tmp_path / "out", root=str(board))
    assert not (tmp_path / "out").exists()


def test_sudo_only_when_asked(model: Path, board: Path, tmp_path: Path) -> None:
    sudo = tmp_path / "bin" / "sudo"
    sudo.write_text(f'#!/bin/sh\ntouch {tmp_path}/used\n[ "$1" != -n ] || shift\nexec "$@"\n')
    sudo.chmod(0o755)
    run_on_board(model, REMOTE, [], tmp_path / "out", root=str(board))
    assert not (tmp_path / "used").exists()
    run_on_board(model, REMOTE, [], tmp_path / "out", sudo=True, root=str(board))
    assert (tmp_path / "used").exists()


def test_sudo_with_a_password(model: Path, board: Path, tmp_path: Path) -> None:
    """As on T3's image. The password goes to sudo's standard input, never into an argument or a file."""
    sudo = tmp_path / "bin" / "sudo"
    sudo.write_text(
        f"""#!/bin/sh
[ "$1" = -S ] || exit 1
echo "$@" >> {tmp_path}/arguments
shift 3; read -r given; [ "$given" = "pa ss\\'" ] || {{ echo "sudo: 1 incorrect password attempt" >&2; exit 1; }}
exec "$@"
"""
    )
    sudo.chmod(0o755)
    with pytest.raises(DeployError, match="sudo on board wants a password"):
        run_on_board(model, REMOTE, [], tmp_path / "out", sudo=True, root=str(board))
    with pytest.raises(DeployError, match="incorrect password"):
        run_on_board(model, REMOTE, [], tmp_path / "out", sudo=True, root=str(board), ask_password=lambda: "no")
    image = tmp_path / "dog.png"
    Image.new("RGB", (4, 4), (1, 1, 1)).save(image)
    secret = "pa ss\\'"
    record = run_on_board(
        model, REMOTE, [image], tmp_path / "out", sudo=True, root=str(board), ask_password=lambda: secret
    )
    assert (record["ran_on"], record["input"]) == ("accelerator", "files")
    files = [path for path in tmp_path.rglob("*") if path.is_file() and path != sudo]
    assert files and not [path for path in files if b"pa ss" in path.read_bytes()]


def test_cli_on_a_pc_says_why(model: Path) -> None:
    result = CliRunner().invoke(app, ["run", str(model), "--host", "board"])
    assert result.exit_code == 1
    assert "this machine is not a known board" in result.output


def test_board_test_runs_deployed_models(model: Path, board: Path, home: Path, tmp_path: Path) -> None:
    deployed = home / ".gemlift" / "artifacts"
    assert [item.status for item in run_models(deployed, False, board)[0]] == ["unknown"]
    deploy(model, REMOTE, str(board))
    sudo = tmp_path / "bin" / "sudo"
    sudo.write_text('#!/bin/sh\nexec "$@"\n')
    sudo.chmod(0o755)
    shutil.copytree(model, board / "usr/lib/gemlift-small/model")
    assert [item.name.split()[1] for item in run_models(deployed, False, board)[0]] == [
        "small/abc",
        "gemlift-small/model",
    ]
    shutil.rmtree(board / "usr/lib/gemlift-small")
    items, records, failures = run_models(deployed, True, board)
    assert [(item.status, item.value) for item in items] == [
        ("ok", "accelerator (node runs: 1 accelerator, 0 cpu)")
    ] * 2
    assert items[1].name == "model small/abc as root"
    assert len(records) == 2
    lines = summary_lines("title", items)
    assert sum("accelerator (node runs" in line for line in lines) == 2

    install_runtime(board, False)
    items, _, _ = run_models(deployed, True, board)
    assert [item.status for item in items] == ["warn", "fail"]  # only root must reach the accelerator
    write(board, "runtime/onnxruntime.py", "print('\\x1b[0m APP: ERROR: no /dev/mem')\nraise OSError('no access')\n")
    items, records, failures = run_models(deployed, False, board)
    reason = "error: OSError: no access | first error in the log: APP: ERROR: no /dev/mem"
    assert (items[0].status, items[0].reason, records) == ("warn", reason, [])
    assert failures[0]["log"][-2:] == ["APP: ERROR: no /dev/mem", "error: OSError: no access"]


def test_reference_model_of_the_image(board: Path, tmp_path: Path) -> None:
    """Needs nothing deployed, and touches nothing of the image."""
    assert stage("t3-gem-o1", tmp_path / "none", board) is None
    given = load_profile("t3-gem-o1").reference_model
    assert given is not None
    write(board, given.model.lstrip("/"), "onnx")
    write(board, f"{given.compiled.lstrip('/')}/subgraph_0_tidl_net.bin", "net")
    install_runtime(board, True)
    runtime = board / "runtime" / "onnxruntime.py"
    runtime.write_text(runtime.read_text().replace('inputs["x"] * 2', f'inputs["{given.input_name}"]'))
    before = sorted(board.rglob("*"))
    folder = stage("t3-gem-o1", tmp_path / "work", board)
    assert folder is not None
    assert (folder / "tidl" / "subgraph_0_tidl_net.bin").read_text() == "net"
    items, records, failures = run_models(tmp_path / "nothing", False, board, folder)
    assert [(item.name.split()[0], item.status) for item in items] == [("models", "unknown"), ("model", "ok")]
    assert items[1].name.startswith("model yolox-nano-lite-from-image/vendor as ")
    assert (records[0]["ran_on"], failures) == ("accelerator", [])
    assert [path for path in sorted(board.rglob("*")) if "__pycache__" not in path.parts] == before


def test_a_hanging_model_is_stopped(model: Path, board: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write(board, "runtime/onnxruntime.py", "import time\ntime.sleep(60)\n")
    monkeypatch.setattr(launch, "LIMIT_S", 1)
    with pytest.raises(launch.RunError, match="stopped after 1 s"):
        launch.launch(model, tmp_path, root=board)


def test_measure(model: Path, board: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    record = run_on_board(model, REMOTE, [], out, root=str(board), repeat=4, warmup=1)
    assert record["runs"] == 1  # the profiled run is not one of the timed ones
    assert [len(samples) for samples in record["timing"]["samples"].values()] == [4, 4, 4]
    assert record["versions"]["sdk"].startswith("11.0")
    report = make_report(record, timing_measurements(record["timing"]), "random", "abc")
    values = {m.metric: m for m in report.measurements}
    assert (values["accelerator_time_median"].value, values["latency_median"].samples) == (0.004, 4)
    assert values["peak_memory"].value > 1
    assert Report.model_validate_json(write_report(report, out).read_text()) == report
    assert "accelerator_time_median" in report_text(report)
    assert "not on the accelerator" not in report_text(report)


def test_statistics() -> None:
    samples = {"latency_ms": [float(n) for n in range(10, 0, -1)], "accelerator_ms": [1.0], "cpu_ms": [1.0]}
    values = {m.metric: m.value for m in timing_measurements({"samples": samples, "peak_memory_mb": 1.0})}
    assert [values[f"latency_{name}"] for name in ("median", "p90", "min", "max")] == [5.5, 9, 1, 10]
