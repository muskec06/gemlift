# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import onnx
import pytest
import yaml
from onnx import TensorProto, helper, numpy_helper
from typer.testing import CliRunner

from gemlift.backends import Status, get_backend
from gemlift.backends.tidl.support import operator_table
from gemlift.cli import app
from gemlift.model.graph import GraphError, input_problems, read_graph
from gemlift.model.manifest import ModelInput

runner = CliRunner()
EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "yolox-nano" / "gemlift.yaml"
SHAPE = [1, 8, 16, 16]


def save(path: Path, nodes: list[onnx.NodeProto], shape: list[Any] = SHAPE, **initializers: Any) -> Path:
    """A graph from `x` to `y`; the output's sizes are left open."""
    tensors = [
        helper.make_tensor(name, TensorProto.INT64, [len(v)], v)
        if isinstance(v, list)
        else helper.make_tensor(name, TensorProto.FLOAT, v, [0.0] * math.prod(v))
        for name, v in initializers.items()
    ]
    graph = helper.make_graph(
        nodes,
        "test",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, shape)],
        [helper.make_tensor_value_info("y", TensorProto.FLOAT, [None] * 4)],
        tensors,
    )
    opsets = [helper.make_opsetid("", 13), helper.make_opsetid("my.ops", 1)]
    onnx.save(helper.make_model(graph, opset_imports=opsets, ir_version=8), str(path))
    return path


def classify(path: Path) -> list[tuple[str, str]]:
    report = get_backend("tidl").support_report(read_graph(path))
    return [(node.status.value, node.reason) for node in report.nodes]


def one(tmp_path: Path, op: str, inputs: list[str] | None = None, **rest: Any) -> tuple[str, str]:
    init = rest.pop("init", {})
    node = helper.make_node(op, inputs or ["x"], ["y"], **rest)
    return classify(save(tmp_path / "m.onnx", [node], **init))[0]


def conv(tmp_path: Path, kernel: int, stride: int, group: int = 1) -> tuple[str, str]:
    weights = (8, 8 // group, kernel, kernel)
    attributes: dict[str, Any] = {"kernel_shape": [kernel] * 2, "strides": [stride] * 2, "group": group}
    return one(tmp_path, "Conv", ["x", "w"], init={"w": weights}, **attributes)


@pytest.mark.parametrize(
    ("kernel", "stride", "group", "reason"),
    [
        (3, 1, 1, ""),
        (3, 2, 8, ""),
        (3, 3, 1, "kernel 3x3 with stride 3"),
        (9, 2, 1, "kernel 9x9 with stride 2 (limit 7)"),
        (11, 4, 1, ""),
        (5, 4, 1, "stride 4 with kernel 5x5 (only 11x11)"),
        (9, 1, 8, "depthwise kernel 9x9 with stride 1 not listed"),
        (9, 1, 2, ""),  # grouped, not depthwise
    ],
)
def test_conv_limits(tmp_path: Path, kernel: int, stride: int, group: int, reason: str) -> None:
    assert conv(tmp_path, kernel, stride, group) == ("doubtful" if reason else "accelerator", reason)


@pytest.mark.parametrize(
    ("op", "attributes", "status"),
    [
        ("Relu", {}, "accelerator"),
        ("Softplus", {}, "cpu"),
        ("Erf", {}, "doubtful"),
        ("MaxPool", {"kernel_shape": [3, 3], "strides": [2, 2]}, "accelerator"),
        ("MaxPool", {"kernel_shape": [5, 5]}, "doubtful"),
        ("Softmax", {"axis": 3}, "accelerator"),
        ("Softmax", {"axis": 1}, "doubtful"),
        ("ArgMax", {"axis": 1}, "accelerator"),
        ("ArgMax", {"axis": 1, "keepdims": 0}, "doubtful"),
        ("ArgMax", {}, "doubtful"),
        ("Thing", {"domain": "my.ops"}, "cpu"),
        ("Relu", {"domain": "my.ops"}, "cpu"),
        ("Cast", {"to": TensorProto.UINT8}, "accelerator"),
    ],
)
def test_operator_status(tmp_path: Path, op: str, attributes: dict[str, Any], status: str) -> None:
    assert one(tmp_path, op, **attributes)[0] == status


def test_cast_inside_the_network(tmp_path: Path) -> None:
    nodes = [
        helper.make_node("Relu", ["x"], ["a"]),
        helper.make_node("Cast", ["a"], ["b"], to=TensorProto.FLOAT),
        helper.make_node("Relu", ["b"], ["y"]),
    ]
    assert classify(save(tmp_path / "m.onnx", nodes))[1] == ("cpu", "only at the network's input or output")


@pytest.mark.parametrize(("step", "status"), [(1, "accelerator"), (2, "doubtful")])
@pytest.mark.parametrize("as_node", [False, True])
def test_slice_step(tmp_path: Path, step: int, status: str, as_node: bool) -> None:
    names = ["starts", "ends", "axes", "steps"]
    values = [[0], [8], [2], [step]]
    node = helper.make_node("Slice", ["x", *names], ["y"])
    if as_node:
        constants = [
            helper.make_node("Constant", [], [n], value=helper.make_tensor(n, TensorProto.INT64, [1], v))
            for n, v in zip(names, values, strict=True)
        ]
        path = save(tmp_path / "m.onnx", [*constants, node])
    else:
        path = save(tmp_path / "m.onnx", [node], **dict(zip(names, values, strict=True)))
    results = classify(path)
    assert [result[0] for result in results] == [status]  # Constant nodes are not counted


def test_groups_put_cpu_first(tmp_path: Path) -> None:
    nodes = [
        helper.make_node("Erf", ["x"], ["a"], name="e"),
        helper.make_node("Softplus", ["a"], ["b"], name="s1"),
        helper.make_node("Softplus", ["b"], ["y"]),
    ]
    report = get_backend("tidl").support_report(read_graph(save(tmp_path / "m.onnx", nodes)))
    assert [(status, op, names) for status, op, _, names in report.groups()] == [
        (Status.CPU, "Softplus", ["s1", "Softplus#2"]),
        (Status.DOUBTFUL, "Erf", ["e"]),
    ]


def test_table_names_are_onnx_operators_in_one_list_only() -> None:
    table = operator_table()
    known = {schema.name for schema in onnx.defs.get_all_schemas_with_history()}
    names = [*table.supported, *table.fused_only, *table.terminal_only]
    assert set(names) <= known
    assert len(names) == len(set(names))


def test_input_problems(tmp_path: Path) -> None:
    graph = read_graph(save(tmp_path / "m.onnx", [helper.make_node("Relu", ["x"], ["y"])]))
    dynamic = read_graph(save(tmp_path / "d.onnx", [helper.make_node("Relu", ["x"], ["y"])], ["n", 8, 16, 16]))
    good = ModelInput(name="x", shape=(1, 8, 16, 16), dtype="float32")
    assert input_problems(good, graph) == []
    assert "not an input of the model (inputs: x)" in input_problems(good.model_copy(update={"name": "z"}), graph)[0]
    wrong = input_problems(ModelInput(name="x", shape=(1, 8), dtype="uint8"), graph)
    assert wrong == [
        "input.shape: manifest [1, 8], model [1, 8, 16, 16]",
        "input.dtype: manifest uint8, model float32",
    ]
    assert input_problems(good, dynamic) == []  # the compiler gets the manifest's sizes
    assert input_problems(good.model_copy(update={"shape": (1, 9, 16, 16)}), dynamic) == [
        "input.shape: manifest [1, 9, 16, 16], model [?, 8, 16, 16]"
    ]


@pytest.mark.parametrize("content", [b"", b"not a model"])
def test_unreadable_model(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "m.onnx"
    path.write_bytes(content)
    with pytest.raises(GraphError, match="not a valid ONNX model"):
        read_graph(path)


def test_new_exports_get_an_explanation(tmp_path: Path) -> None:
    """What today's PyTorch writes: weights in a second file, a new opset, half precision."""
    path = save(tmp_path / "m.onnx", [helper.make_node("Add", ["x", "w"], ["y"])], w=(1,))
    model = onnx.load(str(path))
    weight = numpy_helper.from_array(numpy_helper.to_array(model.graph.initializer[0]), "w")
    model.graph.initializer[0].CopyFrom(weight)  # only raw data goes to the second file
    onnx.save(model, str(tmp_path / "two.onnx"), save_as_external_data=True, location="two.data", size_threshold=0)
    with pytest.raises(GraphError, match="external_data=False"):
        read_graph(tmp_path / "two.onnx")

    model = onnx.load(str(path))
    model.opset_import[0].version = 21
    model.ir_version = 10
    onnx.save(model, str(path))
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    data["source"] |= {"url": path.as_uri(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    data["input"] = {"name": "x", "shape": SHAPE, "dtype": "float32"}
    del data["calibration_set"], data["test_set"]
    manifest = tmp_path / "gemlift.yaml"
    manifest.write_text(yaml.safe_dump(data), encoding="utf-8")
    options = [str(manifest), "--models-dir", str(tmp_path / "models")]
    runner.invoke(app, ["model", "fetch", *options])
    for command in (["model", "support"], ["compile", "--random-calibration", "1"]):
        result = runner.invoke(app, [*command, *options])
        assert result.exit_code == 1
        assert "opset 21, the vendor tools read up to 19; export with opset_version=18" in result.output


def test_control_flow_is_named(tmp_path: Path) -> None:
    body = helper.make_graph([], "body", [], [])
    node = helper.make_node("If", ["x"], ["y"], name="if", then_branch=body, else_branch=body)
    model = helper.make_model(helper.make_graph([node], "g", [], []))
    (path := tmp_path / "m.onnx").write_bytes(model.SerializeToString())
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(onnx.checker, "check_model", lambda _: None)  # a graph this small is not valid
        (found,) = get_backend("tidl").support_report(read_graph(path)).nodes
    assert (found.status.value, "refuse the whole model" in found.reason) == ("cpu", True)


def test_cli_support(tmp_path: Path) -> None:
    path = save(tmp_path / "small.onnx", [helper.make_node("Softplus", ["x"], ["y"], name="act")])
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    del data["calibration_set"], data["test_set"]
    data["source"] |= {"url": path.as_uri(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    data["input"] = {"name": "x", "shape": SHAPE, "dtype": "float32"}
    manifest = tmp_path / "gemlift.yaml"
    manifest.write_text(yaml.safe_dump(data), encoding="utf-8")
    options = [str(manifest), "--models-dir", str(tmp_path / "models")]

    early = runner.invoke(app, ["model", "support", *options])
    assert early.exit_code == 1
    assert "run 'gemlift model fetch' first" in early.output

    runner.invoke(app, ["model", "fetch", *options])
    result = runner.invoke(app, ["model", "support", *options])
    assert result.exit_code == 0
    assert "expected, not verified" in result.output
    assert "cpu       Softplus x1: operator not supported" in result.output
    nodes = json.loads(runner.invoke(app, ["model", "support", *options, "--json"]).output)["nodes"]
    assert nodes == [{"name": "act", "op": "Softplus", "status": "cpu", "reason": "operator not supported"}]

    data["input"]["name"] = "wrong"
    manifest.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert "input.name: 'wrong'" in runner.invoke(app, ["model", "support", *options]).output
