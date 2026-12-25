# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Plain view of an ONNX graph, so that only this module touches the onnx package."""

from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import onnx
from google.protobuf.message import DecodeError
from onnx import helper, numpy_helper, shape_inference

from gemlift.model.manifest import ModelInput

DTYPES: dict[int, str] = {
    onnx.TensorProto.FLOAT: "float32",
    onnx.TensorProto.UINT8: "uint8",
    onnx.TensorProto.INT8: "int8",
}


class GraphError(Exception):
    """The file is not a readable ONNX model."""


@dataclass(frozen=True)
class Node:
    name: str
    op: str
    domain: str
    """Empty for standard ONNX operators."""
    terminal: bool
    """True when the node touches an input or output of the network."""
    attributes: dict[str, Any] = field(default_factory=dict[str, Any])
    rank: int | None = None
    """Number of dimensions of the first input, if known."""
    input_channels: int | None = None
    constants: dict[int, tuple[int, ...]] = field(default_factory=dict[int, "tuple[int, ...]"])
    """Small constant integer inputs by position."""

    def integer(self, name: str, default: int) -> int:
        return int(self.attributes.get(name, default))

    def integers(self, name: str) -> tuple[int, ...]:
        return tuple(self.attributes.get(name, ()))

    def text(self, name: str, default: str) -> str:
        value = self.attributes.get(name, default)
        return value.decode() if isinstance(value, bytes) else str(value)

    def constant_input(self, position: int) -> tuple[int, ...]:
        return self.constants.get(position, ())

    def axis_from_end(self, default: int) -> int | None:
        """The axis attribute as a negative index; None when the rank is needed but unknown."""
        axis = self.integer("axis", default)
        if axis < 0:
            return axis
        return axis - self.rank if self.rank is not None else None


@dataclass(frozen=True)
class GraphInput:
    name: str
    shape: tuple[int | None, ...]
    """None for a dimension that is not fixed."""
    dtype: str


@dataclass(frozen=True)
class Graph:
    inputs: tuple[GraphInput, ...]
    nodes: tuple[Node, ...]
    """Without Constant nodes, in file order."""
    opset: int
    """Version of the standard ONNX operators."""


def following(path: Path, names: Sequence[str]) -> list[str]:
    """These nodes and all that use their results, in file order. The names must be unique: they go to a compiler."""
    try:
        nodes = onnx.ModelProto.FromString(path.read_bytes()).graph.node
    except (OSError, DecodeError) as exc:
        raise GraphError(f"{path}: not a readable ONNX model") from exc
    if unknown := sorted(set(names) - {node.name for node in nodes}):
        raise GraphError(f"no node is called {', '.join(unknown)}")
    found: list[str] = []
    results: set[str] = set()
    for node in nodes:  # in a valid file each node comes after those it uses
        if node.name in names or results & set(node.input):
            if not node.name:
                raise GraphError(f"a node that follows has no name ({node.op_type})")
            found.append(node.name)
            results |= set(node.output)
    return found


def with_outputs(path: Path, names: Sequence[str]) -> bytes:
    """The model with these tensors as its outputs, without the nodes and weights that they do not need."""
    try:
        model = shape_inference.infer_shapes(onnx.ModelProto.FromString(path.read_bytes()))
    except (OSError, DecodeError, shape_inference.InferenceError) as exc:
        raise GraphError(f"{path}: not a readable ONNX model") from exc
    graph = model.graph
    known = {info.name: info for info in (*graph.value_info, *graph.output)}
    made = {name for node in graph.node for name in node.output}
    if unknown := sorted(set(names) - (known.keys() & made)):
        raise GraphError(f"the model has no tensor called {', '.join(unknown)}")
    needed = set(names)
    nodes: list[onnx.NodeProto] = []
    for node in reversed(graph.node):  # in a valid file each node comes after those it uses
        if needed & set(node.output):
            nodes.append(node)
            needed |= set(node.input)
    kept = [known[name] for name in names]
    weights = [tensor for tensor in graph.initializer if tensor.name in needed]
    inputs = [info for info in graph.input if info.name in needed]
    del graph.node[:], graph.output[:], graph.initializer[:], graph.input[:], graph.value_info[:]
    graph.node.extend(reversed(nodes))
    graph.output.extend(kept)
    graph.initializer.extend(weights)
    graph.input.extend(inputs)
    return model.SerializeToString()


def read_graph(path: Path) -> Graph:
    try:
        model = onnx.ModelProto.FromString(path.read_bytes())
        if any(tensor.data_location == onnx.TensorProto.EXTERNAL for tensor in model.graph.initializer):
            raise GraphError(
                f"{path}: the weights are in a second file; put both in one, "
                "with external_data=False in torch.onnx.export or with onnx.save(onnx.load(old), new)"
            )
        if any(not info.type.WhichOneof("value") for info in model.graph.output):
            with suppress(shape_inference.InferenceError):  # some exporters leave the output's type out
                model = shape_inference.infer_shapes(model)
        onnx.checker.check_model(model)  # pyright: ignore[reportUnknownMemberType]
    except OSError as exc:
        raise GraphError(f"{path}: {exc.strerror}") from exc
    except (DecodeError, onnx.checker.ValidationError) as exc:
        raise GraphError(f"{path}: not a valid ONNX model: {str(exc).splitlines()[0]}") from exc
    with suppress(shape_inference.InferenceError):  # shapes only sharpen the report
        model = shape_inference.infer_shapes(model)
    graph = model.graph

    shapes = {info.name: _shape(info) for info in (*graph.input, *graph.value_info, *graph.output)}
    tensors = {tensor.name: tensor for tensor in graph.initializer}
    for node in graph.node:
        if node.op_type == "Constant" and node.attribute and node.attribute[0].name == "value":
            tensors[node.output[0]] = node.attribute[0].t
    shapes.update({name: tuple(tensor.dims) for name, tensor in tensors.items()})

    # Old models list their weights as inputs too.
    opset = next((item.version for item in model.opset_import if item.domain in ("", "ai.onnx")), 1)
    inputs = [info for info in graph.input if info.name not in tensors]
    ends = {info.name for info in inputs} | {info.name for info in graph.output}
    nodes = [
        _node(node, index, ends, shapes, tensors) for index, node in enumerate(graph.node) if node.op_type != "Constant"
    ]
    return Graph(tuple(GraphInput(i.name, _shape(i), _dtype(i)) for i in inputs), tuple(nodes), opset)


def input_problems(expected: ModelInput, graph: Graph) -> list[str]:
    """Differences between the manifest's input and the model's."""
    names = [item.name for item in graph.inputs]
    if expected.name not in names:
        return [f"input.name: '{expected.name}' is not an input of the model (inputs: {', '.join(names)})"]
    problems: list[str] = []
    if len(names) > 1:
        problems.append(f"input: the model has {len(names)} inputs, only one is supported: {', '.join(names)}")
    actual = graph.inputs[names.index(expected.name)]
    fits = len(actual.shape) == len(expected.shape) and all(
        have in (None, want) for have, want in zip(actual.shape, expected.shape, strict=False)
    )
    if not fits:
        problems.append(f"input.shape: manifest {_text(expected.shape)}, model {_text(actual.shape)}")
    if actual.dtype != expected.dtype:
        hint = "; export in float32" if actual.dtype == "float16" else ""
        problems.append(f"input.dtype: manifest {expected.dtype}, model {actual.dtype}{hint}")
    return problems


def _node(
    node: onnx.NodeProto,
    index: int,
    ends: set[str],
    shapes: dict[str, tuple[int | None, ...]],
    tensors: dict[str, onnx.TensorProto],
) -> Node:
    shape = shapes.get(node.input[0]) if node.input else None
    constants = {
        position: _integers(tensors[name])
        for position, name in enumerate(node.input)
        if name in tensors and tensors[name].data_type == onnx.TensorProto.INT64 and len(tensors[name].dims) <= 1
    }
    return Node(
        name=node.name or f"{node.op_type}#{index}",
        op=node.op_type,
        domain="" if node.domain == "ai.onnx" else node.domain,
        terminal=any(name in ends for name in (*node.input, *node.output)),
        attributes={a.name: helper.get_attribute_value(a) for a in node.attribute},
        rank=len(shape) if shape else None,
        input_channels=shape[1] if shape and len(shape) > 1 else None,
        constants=constants,
    )


def _integers(tensor: onnx.TensorProto) -> tuple[int, ...]:
    array = cast(Any, numpy_helper.to_array(tensor))  # pyright: ignore[reportUnknownMemberType]
    return tuple(int(value) for value in array.flatten())


def _shape(info: onnx.ValueInfoProto) -> tuple[int | None, ...]:
    dims = info.type.tensor_type.shape.dim
    return tuple(d.dim_value if d.HasField("dim_value") and d.dim_value > 0 else None for d in dims)


def _dtype(info: onnx.ValueInfoProto) -> str:
    number = info.type.tensor_type.elem_type
    return DTYPES.get(number) or onnx.TensorProto.DataType.Name(number).lower()


def _text(shape: tuple[int | None, ...]) -> str:
    return "[" + ", ".join("?" if size is None else str(size) for size in shape) + "]"
