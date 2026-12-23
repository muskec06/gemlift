# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Expected operator placement for TIDL, from operators.yaml and a few documented limits.

The limits cover what can be read off a node and commonly goes wrong. They are
not complete: "accelerator" means no known obstacle.
"""

from collections.abc import Callable
from functools import cache
from pathlib import Path

from gemlift.backends.base import NodeSupport, Status, SupportReport
from gemlift.model.graph import Graph, Node
from gemlift.schema import Strict, load_yaml

DEPTHWISE = {(3, 1), (3, 2), (5, 2), (7, 1), (7, 2)}
"""(kernel, stride) pairs of fully grouped convolutions."""


class OperatorTable(Strict):
    release: str
    source: str
    supported: frozenset[str]
    fused_only: frozenset[str]
    terminal_only: frozenset[str]


@cache
def operator_table() -> OperatorTable:
    return load_yaml(Path(__file__).with_name("operators.yaml"), OperatorTable)


def support_report(graph: Graph) -> SupportReport:
    table = operator_table()
    nodes = tuple(_classify(node, table) for node in graph.nodes)
    return SupportReport(backend="tidl", release=table.release, source=table.source, nodes=nodes)


def _classify(node: Node, table: OperatorTable) -> NodeSupport:
    def result(status: Status, reason: str = "") -> NodeSupport:
        return NodeSupport(name=node.name, op=node.op, status=status, reason=reason)

    if node.domain:
        return result(Status.CPU, f"custom operator of domain '{node.domain}'")
    if node.op in ("Loop", "If", "Scan"):
        return result(Status.CPU, "control flow; the compiler can refuse the whole model, export without it")
    if node.op == "ReduceMean" and node.rank == 4:
        axes = node.integers("axes") or node.constant_input(1)
        if sorted(axis % 4 for axis in axes) == [2, 3]:
            return result(Status.ACCELERATOR)  # compiled as GlobalAveragePool, see worker.py
    if node.op in table.fused_only:
        return result(Status.DOUBTFUL, "only as part of a fused pattern")
    if node.op in table.terminal_only:
        if node.terminal:
            return result(Status.ACCELERATOR)
        return result(Status.CPU, "only at the network's input or output")
    if node.op not in table.supported:
        return result(Status.CPU, "operator not supported")
    limit = _LIMITS.get(node.op)
    reason = limit(node) if limit else ""
    return result(Status.DOUBTFUL if reason else Status.ACCELERATOR, reason)


# Each limit returns the reason a use is outside the documentation, or "".


def _conv(node: Node) -> str:
    kernel = node.integers("kernel_shape")
    strides = node.integers("strides") or (1,) * len(kernel)
    if len(set(strides)) > 1:
        return f"stride {_size(strides)} differs between height and width"
    if not kernel:
        return ""
    stride = strides[0]
    depthwise = node.integer("group", 1) > 1 and node.integer("group", 1) == node.input_channels
    if depthwise and (len(set(kernel)) > 1 or (kernel[0], stride) not in DEPTHWISE):
        return f"depthwise kernel {_size(kernel)} with stride {stride} not listed"
    if set(kernel) == {3} and stride == 3:
        return "kernel 3x3 with stride 3"
    if max(kernel) > 7 and stride == 2:
        return f"kernel {_size(kernel)} with stride 2 (limit 7)"
    if stride == 4 and set(kernel) != {11}:
        return f"stride 4 with kernel {_size(kernel)} (only 11x11)"
    return ""


def _conv_transpose(node: Node) -> str:
    kernel, strides = node.integers("kernel_shape"), node.integers("strides")
    if kernel and (kernel not in ((4, 4), (2, 2)) or strides != (2, 2)):
        return f"kernel {_size(kernel)} with stride {_size(strides) or '1'} (only 4x4 and 2x2 with stride 2)"
    return "group is not 1" if node.integer("group", 1) != 1 else ""


def _pool(node: Node) -> str:
    if any(value != 1 for value in node.integers("dilations")):
        return "dilation is not 1"
    if node.integer("storage_order", 0) != 0:
        return "storage_order is not 0"
    kernel = node.integers("kernel_shape")
    strides = node.integers("strides") or (1,) * len(kernel)
    if any(value > 3 for value in kernel) or any(value > 2 for value in strides) or len(set(kernel)) > 1:
        return f"kernel {_size(kernel)} with stride {_size(strides)} not validated by the vendor (up to 3x3, stride 2)"
    return ""


def _argmax(node: Node) -> str:
    if node.integer("keepdims", 1) != 1:
        return "keepdims is not 1"
    if node.integer("select_last_index", 0) != 0:
        return "select_last_index is not 0"
    axis = node.axis_from_end(0)
    return f"axis {axis} (only -3)" if axis not in (None, -3) else ""


def _concat(node: Node) -> str:
    axis = node.axis_from_end(0)
    return f"axis {axis} (only -3, -2, -1)" if axis is not None and axis < -3 else ""


def _softmax(node: Node) -> str:
    axis = node.axis_from_end(-1)
    return f"axis {axis} (only width and height)" if axis is not None and axis < -2 else ""


def _resize(node: Node) -> str:
    mode = node.text("mode", "nearest")
    return f"mode '{mode}' (only nearest and linear)" if mode not in ("nearest", "linear") else ""


def _slice(node: Node) -> str:
    steps = node.constant_input(4)
    return "step is not 1 (only inside a patch merging pattern)" if any(step != 1 for step in steps) else ""


_LIMITS: dict[str, Callable[[Node], str]] = {
    "ArgMax": _argmax,
    "AveragePool": _pool,
    "Concat": _concat,
    "Conv": _conv,
    "ConvTranspose": _conv_transpose,
    "MaxPool": _pool,
    "Resize": _resize,
    "Slice": _slice,
    "Softmax": _softmax,
    "Upsample": _resize,
}


def _size(values: tuple[int, ...]) -> str:
    return "x".join(str(value) for value in values)
