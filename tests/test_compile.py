# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import hashlib
import io
import json
import shutil
import subprocess
import tarfile
from pathlib import Path
from typing import Any, Literal

import numpy
import onnx
import pytest
import yaml
from onnx import TensorProto, helper, numpy_helper
from onnx.reference import ReferenceEvaluator
from PIL import Image
from typer.testing import CliRunner

from gemlift.backends import CompileRequest, ToolchainError, get_backend
from gemlift.backends.tidl import compiler, toolchain, worker
from gemlift.cli import _compile_text, app
from gemlift.compile import Compiled, compile_manifest
from gemlift.deploy import code_archive
from gemlift.model import fetch_model, load_manifest
from gemlift.model.graph import following
from gemlift.model.manifest import BoxLimits

runner = CliRunner()
ROOT = Path(__file__).resolve().parent.parent
LOG = """noise
|  Node   |  Node Name  |                       Reason                        |
-------------------------------------------------------------------------------
| Slice   | Slice_34    | Non-singular stride are not supported individually  |
| MaxPool | MaxPool_173 | Kernel size (13x13) with stride (1x1) not supported |
-------------------------------------------------------------------------------
\x1b[35;1m============================= [Parsing Completed] ====
| Total | other | table |
"""


@pytest.fixture
def manifest(tmp_path: Path) -> Path:
    """A fetched two-node model: a convolution the accelerator takes and a Softplus it does not."""
    weights = helper.make_tensor("w", TensorProto.FLOAT, [4, 3, 3, 3], [((i * 7) % 11 - 5) / 10 for i in range(108)])
    graph = helper.make_graph(
        [
            helper.make_node("Conv", ["x", "w"], ["a"], name="conv", kernel_shape=[3, 3], pads=[1, 1, 1, 1]),
            helper.make_node("Softplus", ["a"], ["y"], name="soft"),
        ],
        "small",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 3, 32, 32])],
        [helper.make_tensor_value_info("y", TensorProto.FLOAT, [1, 4, 32, 32])],
        [weights],
    )
    source = tmp_path / "small.onnx"
    onnx.save(helper.make_model(graph, opset_imports=[helper.make_opsetid("", 11)], ir_version=6), str(source))
    data = yaml.safe_load((ROOT / "examples" / "yolox-nano" / "gemlift.yaml").read_text(encoding="utf-8"))
    del data["calibration_set"], data["test_set"]
    data["name"] = "small"
    data["source"] |= {"url": source.as_uri(), "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    data["input"] = {"name": "x", "shape": [1, 3, 32, 32], "dtype": "float32"}
    data["preprocessing"]["scale"] = [0.01, 0.01, 0.01]
    path = tmp_path / "gemlift.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    fetch_model(load_manifest(path), tmp_path / "models")
    return path


def compile_cli(manifest: Path, vendor: Path, artifacts: str = "artifacts", count: int = 2) -> tuple[int, str]:
    """count 0: use the manifest's calibration set."""
    folder = manifest.parent
    options = ["--models-dir", str(folder / "models"), "--artifacts-dir", str(folder / artifacts)]
    options += ["--vendor-dir", str(vendor), "--random-calibration", str(count)]
    result = runner.invoke(app, ["compile", str(manifest), *options])
    return result.exit_code, result.output


@pytest.fixture
def fake_worker(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def run(_: Path, arguments: list[str], mounts: dict[str, tuple[Path, bool]], log: Path) -> dict[str, Any]:
        calls.append(arguments[0])
        json.loads(arguments[1])
        log.write_text(LOG)
        if arguments[0] == "emulate":
            outputs = [{"name": "y", "same_shape": True, "correlation": 0.99}]
            return {"inputs": 2, "outputs": outputs, "detections": None}
        (mounts["/out"][0] / "model.onnx").write_bytes(b"compiled")
        return {"nodes": 3, "offloaded": 1, "subgraphs": 1}

    monkeypatch.setattr(compiler, "run_worker", run)
    return calls


def test_low_correlation_is_a_warning() -> None:
    def text(correlation: float, offloaded: int = 1) -> str:
        output = {"name": "y", "same_shape": True, "correlation": correlation}
        result = {
            "nodes": 1,
            "offloaded": offloaded,
            "subgraphs": 1,
            "cpu_nodes": [],
            "detections": None,
            "emulated_inputs": 1,
            "emulation": [output],
        }
        return _compile_text(Compiled(Path("a"), {"result": result, "calibration": "images:10:x"}, reused=False))

    assert "warning: under 0.95" in text(0.8)
    assert "warning" not in text(0.99)
    assert "warning: nothing runs on the accelerator" in text(0.99, offloaded=0)


def test_compile_reuse_and_repair(manifest: Path, fake_worker: list[str]) -> None:
    code, output = compile_cli(manifest, Path("none"))
    assert code == 0
    assert "1 of 3 nodes for the accelerator, 2 on the CPU (subgraphs: 1)" in output
    assert "cpu  MaxPool MaxPool_173: Kernel size (13x13) with stride (1x1) not supported" in output
    assert "do not use these artifacts to judge accuracy" in output
    (record_path,) = manifest.parent.glob("artifacts/small/*/artifact.json")
    record = json.loads(record_path.read_text())
    assert (record["board"], record["sdk"], record["calibration"]) == ("t3-gem-o1", "11.0", "random:2")

    assert "already compiled" in compile_cli(manifest, Path("none"))[1]
    assert fake_worker == ["compile", "emulate"]
    (record_path.parent / "model.onnx").write_bytes(b"damaged")
    assert ": compiled" in compile_cli(manifest, Path("none"))[1]
    assert ": compiled" in compile_cli(manifest, Path("none"), count=3)[1]
    assert len(list(manifest.parent.glob("artifacts/small/*/artifact.json"))) == 2


def test_calibration_images(manifest: Path, fake_worker: list[str]) -> None:
    code, output = compile_cli(manifest, Path("none"), count=0)
    assert code == 1
    assert "calibration_set: not set" in output

    images = manifest.parent / "images"
    images.mkdir()
    manifest.write_text(manifest.read_text() + "calibration_set: images\n")
    assert "no images" in compile_cli(manifest, Path("none"), count=0)[1]
    (images / "a.png").write_bytes(b"one")
    code, output = compile_cli(manifest, Path("none"), count=0)
    assert code == 0
    assert "note: 1 calibration images; at least 10 are recommended" in output
    assert "judge accuracy" not in output
    (images / "a.png").write_bytes(b"two")  # other content, other artifact
    assert ": compiled" in compile_cli(manifest, Path("none"), count=0)[1]
    assert fake_worker == ["compile", "emulate"] * 2


def test_tools_must_fit_the_board(manifest: Path, fake_worker: list[str]) -> None:
    model = load_manifest(manifest)
    newer = model.model_copy(update={"target": model.target.model_copy(update={"sdk": "11.1"})})
    folder = manifest.parent
    with pytest.raises(ToolchainError, match=r"tidl tools 11_00_06_00 compile for SDK 11\.0, not 11\.1"):
        compile_manifest(newer, [], 2, folder / "models", folder, folder / "artifacts")
    assert fake_worker == []


def test_failed_compile_leaves_no_artifact(manifest: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: Any) -> dict[str, Any]:
        raise ToolchainError("broken")

    monkeypatch.setattr(compiler, "run_worker", fail)
    code, output = compile_cli(manifest, Path("none"))
    assert code == 1
    assert output.endswith(".log\nerror: broken\n")
    assert not list(manifest.parent.glob("artifacts/small/*/artifact.json"))


def request(manifest: Path, **changes: Any) -> CompileRequest:
    model = load_manifest(manifest)
    base = {"model": manifest, "input": model.input, "preprocessing": model.preprocessing}
    return CompileRequest.model_validate({**base, "random_calibration": 4, "options": {}, "files": {}, **changes})


def test_options_from_the_manifest(manifest: Path) -> None:
    result = compiler.options(request(manifest, options={"tensor_bits": 16}, files={"meta": Path("/x/m.prototxt")}))
    assert (result["tensor_bits"], result["meta"]) == (16, "/extra/m.prototxt")
    assert result["advanced_options:calibration_frames"] == 4
    with pytest.raises(ToolchainError, match="set by gemlift itself: artifacts_folder"):
        compiler.options(request(manifest, options={"artifacts_folder": "/"}))


def test_box_limits(manifest: Path, tmp_path: Path) -> None:
    text = "nms_param {\n nms_threshold: 0.45\n top_k: 200\n}\nkeep_top_k: 200\nconfidence_threshold: 0.3\n"
    limits = BoxLimits(min_score=0.01, candidates=1000)
    changed = compiler.with_limits(text, limits)
    assert changed == text.replace("top_k: 200\n}", "top_k: 1000\n}").replace("0.3", "0.01")
    with pytest.raises(ToolchainError, match="'top_k' occurs 0 times"):
        compiler.with_limits("confidence_threshold: 0.3", limits)
    asked = request(manifest)
    assert "box_limits" not in compiler.compile_key(asked)  # older artifacts keep their key
    asked = asked.model_copy(update={"box_limits": limits})
    assert compiler.compile_key(asked)["box_limits"] == {"min_score": 0.01, "candidates": 1000}
    with pytest.raises(ToolchainError, match="needs 'object_detection:meta_layers_names_list'"):
        compiler.compile_model(asked, tmp_path, tmp_path, tmp_path / "x.log")


def test_cpu_table_of_any_width() -> None:
    log = "|   Node   | Node Name |  Reason  |\n----\n| Softplus | soft      | Not here |\n----\n"
    (node,) = compiler.cpu_nodes(log)
    assert (node.op, node.name, node.reason) == ("Softplus", "soft", "Not here")
    assert [node.name for node in compiler.cpu_nodes(LOG)] == ["Slice_34", "MaxPool_173"]


def test_no_cpu_table() -> None:
    assert compiler.cpu_nodes("all fine\n") == ()


def test_detections_are_matched_by_object() -> None:
    def side(*boxes: list[float]) -> list[Any]:
        rows = numpy.array(boxes, dtype="float32")
        return [rows[:, :5], rows[:, 5]]

    cpu = side([0, 0, 10, 10, 0.9, 1], [0, 0, 10, 11, 0.8, 1], [50, 50, 60, 60, 0.7, 2], [0, 0, 9, 9, 0.1, 3])
    emulated = side([0, 0, 10, 10, 0.9, 1], [50, 50, 60, 60, 0.7, 4], [-1, -1, -1, -1, 0, -1])
    counts = {"cpu": 3, "cpu_found": 2, "emulated": 2, "emulated_found": 1}
    assert worker.compare_detections([(cpu, emulated)]) == counts
    with_batch = [output[None] for output in cpu]
    assert worker.compare_detections([(with_batch, emulated)]) == counts
    assert worker.compare_detections([([cpu[0]], [cpu[0]])]) is None


def test_offload_counts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "allowedNode.txt").write_text("2\n3\n6\n7\n8\n2\n10\n11\n")
    (tmp_path / "onnxrtMetaData.txt").write_text("numGraphNodes=9\n0:subGraphName=subgraph_0\n")
    monkeypatch.setattr(worker, "ARTIFACTS", tmp_path)
    assert worker._offload() == {"nodes": 9, "offloaded": 5, "subgraphs": 2}


def docker_runs() -> bool:
    return bool(shutil.which("docker")) and not subprocess.run(["docker", "info"], capture_output=True).returncode


@pytest.fixture
def real_vendor() -> Path:
    if not docker_runs():
        pytest.skip("Docker daemon not running")
    vendor = get_backend("tidl").vendor()
    for file in vendor.list.files:
        vendor.fetch(file, ROOT / "vendor")
    return ROOT / "vendor"


@pytest.mark.slow
def test_real_container_offers_the_compiler(real_vendor: Path) -> None:
    assert "TIDLCompilationProvider" in get_backend("tidl").check_tools(real_vendor)


@pytest.mark.slow
def test_real_compile(manifest: Path, real_vendor: Path) -> None:
    records: list[dict[str, Any]] = []
    for artifacts in ("first", "second"):
        code, output = compile_cli(manifest, real_vendor, artifacts)
        assert code == 0, output
        (path,) = manifest.parent.glob(f"{artifacts}/small/*/artifact.json")
        records.append(json.loads(path.read_text()))
    result = records[0]["result"]
    assert (result["nodes"], result["offloaded"], result["cpu_nodes"][0]["name"]) == (2, 1, "soft")
    assert result["emulation"][0]["correlation"] > 0.99
    # The vendor's net.bin holds leftover memory addresses, so only the other files repeat byte for byte.
    first, second = ({n: h for n, h in r["files"].items() if not n.endswith("net.bin")} for r in records)
    assert first == second
    assert records[0]["key"] == records[1]["key"]


def free_batch(manifest: Path) -> None:
    """The model as PyTorch often exports it, with a free batch size."""
    source = manifest.parent / "small.onnx"
    model = onnx.load(str(source))
    for info in (*model.graph.input, *model.graph.output):
        info.type.tensor_type.shape.dim[0].dim_param = "batch"
    onnx.save(onnx.shape_inference.infer_shapes(model), str(source))
    new_source(manifest)


def new_source(manifest: Path) -> None:
    source = manifest.parent / "small.onnx"
    data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    data["source"]["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest.write_text(yaml.safe_dump(data), encoding="utf-8")
    fetch_model(load_manifest(manifest), manifest.parent / "models")


def test_free_batch_gets_the_manifests_size(manifest: Path) -> None:
    free_batch(manifest)
    model = onnx.load(str(manifest.parent / "small.onnx"))
    assert model.graph.value_info[0].type.tensor_type.shape.dim[0].dim_param == "batch"
    worker.fix_input(model.graph, {"name": "x", "shape": [1, 3, 32, 32]})
    fixed = onnx.shape_inference.infer_shapes(model).graph
    sizes = [[d.dim_value for d in i.type.tensor_type.shape.dim] for i in (*fixed.input, *fixed.value_info)]
    assert sizes == [[1, 3, 32, 32], [1, 4, 32, 32]]
    assert [d.dim_value for d in fixed.output[0].type.tensor_type.shape.dim] == [1, 4, 32, 32]


@pytest.mark.parametrize("keep", [0, 1])
@pytest.mark.parametrize("opset", [17, 18])
def test_forms_of_new_exporters(keep: int, opset: int) -> None:
    """Mean over height and width, and Reshape with allowzero, as torch.onnx.export writes them."""

    def integers(name: str, values: list[int]) -> onnx.TensorProto:
        return numpy_helper.from_array(numpy.array(values, dtype="int64"), name)

    old = opset < 18
    mean = helper.make_node("ReduceMean", ["x"] if old else ["x", "axes"], ["m"], "mean", keepdims=keep)
    if old:
        mean.attribute.append(helper.make_attribute("axes", [2, 3]))
    graph = helper.make_graph(
        [
            mean,
            helper.make_node("Reshape", ["m", "shape"], ["y"], "view", allowzero=1),
            helper.make_node("ReduceMean", ["x"] if old else ["x", "all"], ["z"], "other", keepdims=1),
        ],
        "g",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 3, 5, 7])],
        [helper.make_tensor_value_info(name, TensorProto.FLOAT, None) for name in "yz"],
        [integers("shape", [1, 3]), *([] if old else [integers("axes", [-1, -2]), integers("all", [1, 2, 3])])],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", opset)], ir_version=8)
    image = numpy.random.default_rng(0).random((1, 3, 5, 7), dtype="float32")
    before: Any = ReferenceEvaluator(model).run(None, {"x": image})
    worker.use_known_forms(model)
    after: Any = ReferenceEvaluator(model).run(None, {"x": image})
    ops = [node.op_type for node in model.graph.node]
    assert ops == ["GlobalAveragePool", *([] if keep else ["Flatten"]), "Reshape", "ReduceMean"]
    assert not model.graph.node[-2].attribute
    for one, other in zip(before, after, strict=True):
        numpy.testing.assert_allclose(one, other, rtol=1e-6)


@pytest.mark.slow
def test_real_compile_with_free_batch(manifest: Path, real_vendor: Path) -> None:
    free_batch(manifest)
    code, output = compile_cli(manifest, real_vendor)
    assert code == 0, output
    assert "1 of 2 nodes for the accelerator" in output


@pytest.mark.slow
def test_real_compile_ends_after_a_relu(manifest: Path, real_vendor: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The compiler looped forever on this before D-055."""
    source = manifest.parent / "small.onnx"
    model = onnx.load(str(source))
    model.graph.node[1].op_type = "Relu"
    onnx.save(model, str(source))
    new_source(manifest)
    monkeypatch.setattr(toolchain, "TIMEOUT_S", 100)
    code, output = compile_cli(manifest, real_vendor)
    assert code == 0, output
    assert "2 of 2 nodes for the accelerator" in output


@pytest.mark.slow
def test_real_compile_with_images(manifest: Path, real_vendor: Path) -> None:
    folder = manifest.parent / "images"
    folder.mkdir()
    for index in range(10):
        noise = numpy.random.default_rng(index).integers(0, 256, (24, 40, 3), dtype="uint8")
        Image.fromarray(noise).save(folder / f"{index}.png")
    manifest.write_text(manifest.read_text() + "calibration_set: images\n")
    code, output = compile_cli(manifest, real_vendor, count=0)
    assert code == 0, output
    (path,) = manifest.parent.glob("artifacts/small/*/artifact.json")
    record = json.loads(path.read_text())
    assert record["calibration"].startswith("images:10:")
    assert record["result"]["emulation"][0]["correlation"] > 0.99

    # The board's runner on these artifacts, in the same container.
    lib, out = manifest.parent / "lib", manifest.parent / "out"
    out.mkdir()
    with tarfile.open(fileobj=io.BytesIO(code_archive("t3-gem-o1"))) as archive:
        archive.extractall(lib)
    unpacked = toolchain.unpack(toolchain.vendor_set(), real_vendor)
    command = toolchain.docker_command(unpacked, {"/model": (path.parent, False), "/out": (out, True)}, [])
    command = [*command[:-1], "-m", "gemlift.onboard.run", "/model", "--out", "/out", "--repeat", "3"]
    at = command.index("PYTHONPATH=/vendor/site")
    command[at] += ":/lib-board"
    command[at + 1 : at + 1] = ["--mount", f"type=bind,source={lib},target=/lib-board,readonly"]
    done = subprocess.run(command, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    ran = json.loads((out / "run.json").read_text())
    assert (ran["ran_on"], ran["node_runs"]["accelerator"]) == ("emulation", 1)
    assert numpy.load(out / "random.0.npy").shape == (1, 4, 32, 32)
    assert len(ran["timing"]["samples"]["latency_ms"]) == 3

    # The same artifacts on this PC, on chosen inputs.
    (manifest.parent / "in").mkdir()
    numpy.save(manifest.parent / "in" / "a.npy", numpy.ones((1, 3, 32, 32), dtype="float32"))
    results: list[Any] = []
    places: tuple[Literal["cpu", "emulation"], ...] = ("cpu", "emulation")
    for place in places:
        (target := manifest.parent / place).mkdir()
        get_backend("tidl").predict(path.parent, "x", place, manifest.parent / "in", target, real_vendor)
        results.append(numpy.load(target / "a.0.npy"))
    assert numpy.abs(results[0] - results[1]).max() < 0.05


def test_nodes_kept_on_the_cpu(manifest: Path, tmp_path: Path) -> None:
    source = manifest.parent / "small.onnx"
    model = onnx.load(str(source))
    first, last = (node.name for node in model.graph.node)
    assert following(source, [first]) == [first, last]
    assert following(source, [last]) == [last]
    asked = request(manifest, model=source, cpu_from=[last])
    assert compiler.options(asked)["deny_list:layer_name"] == last
    with pytest.raises(ToolchainError, match=r"compile\.cpu_from: no node is called head"):
        compiler.options(request(manifest, model=source, cpu_from=["head"]))
    with pytest.raises(ToolchainError, match="not both"):
        compiler.options(request(manifest, model=source, cpu_from=[last], options={"deny_list:layer_name": last}))
    row = f"| Node | Node Name | Reason |\n| Softmax | {last} | Node {last} added as specified in deny list |\n"
    assert compiler.cpu_nodes(row)[0].reason == "as the manifest asks"


def test_people_are_matched_by_their_joints_too() -> None:
    def person(shift: float) -> list[Any]:
        joints = [value for x in (10, 20, 30) for value in (x, 50 + shift, 0.9)]
        return [numpy.array([[[[0, 0, 40, 100, 0.9, 0, *joints]]]], dtype="float32")]

    near, far = worker.compare_detections([(person(0), person(4))], "boxes_points"), person(8)
    assert near == {"cpu": 1, "cpu_found": 1, "emulated": 1, "emulated_found": 1}
    found = worker.compare_detections([(person(0), far)], "boxes_points")
    assert found == {"cpu": 1, "cpu_found": 0, "emulated": 1, "emulated_found": 0}


def test_share_of_same_pixels() -> None:
    classes = numpy.array([[[[0, 1], [2, 2]]]])
    other = numpy.array([[[[0, 1], [2, 0]]]])
    assert worker.same_pixels([([classes], [classes]), ([classes], [other])]) == 0.75
    scores = numpy.concatenate([classes == n for n in range(3)], axis=1).astype("float32")
    assert worker.same_pixels([([scores], [scores])]) == 1.0
