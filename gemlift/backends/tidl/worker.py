# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Runs inside the container (Python 3.10, see container/requirements.txt); from gemlift only /preprocess.py.

The vendor libraries print to stdout until the process ends, so the result
goes to /result/result.json. Paths: /model.onnx (in), /out (artifact folder).
"""

import argparse
import importlib
import itertools
import json
import os
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

RESULT = Path("/result/result.json")
SOURCE = "/model.onnx"
MODEL = "/out/model.onnx"
ARTIFACTS = Path("/out/tidl")
CPU = "CPUExecutionProvider"
EMULATED_INPUTS = 10
IR_VERSION = 9
"""Newest file format the vendor's ONNX Runtime reads. Later ones add nothing that the opsets it knows can use."""
CONFIDENT = 0.5
NEAR_POINT = 0.05
"""Share of the box height two points may be apart."""


def check(_: "dict[str, Any]") -> "dict[str, Any]":
    runtime: Any = importlib.import_module("onnxruntime")
    return {"onnxruntime": runtime.__version__, "providers": list(runtime.get_available_providers())}


def compile_model(config: "dict[str, Any]") -> "dict[str, Any]":
    onnx: Any = importlib.import_module("onnx")
    runtime: Any = importlib.import_module("onnxruntime")
    # The compiler needs the shape of every tensor inside the model file.
    model = onnx.load(SOURCE)
    model.ir_version = min(model.ir_version, IR_VERSION)
    fix_input(model.graph, config["input"])
    use_known_forms(model)
    onnx.save(onnx.shape_inference.infer_shapes(model), MODEL)
    ARTIFACTS.mkdir()
    options = {
        "tidl_tools_path": os.environ["TIDL_TOOLS_PATH"],
        "artifacts_folder": str(ARTIFACTS),
        **config["options"],
    }
    session = runtime.InferenceSession(
        MODEL, providers=["TIDLCompilationProvider", CPU], provider_options=[options, {}]
    )
    for tensor in _inputs(config):
        session.run(None, {config["input"]["name"]: tensor})
    del session  # writes the last files
    shutil.rmtree(ARTIFACTS / "tempDir", ignore_errors=True)
    return _offload()


def fix_input(graph: Any, wanted: "dict[str, Any]") -> None:
    """Give an input exported with a free size, mostly the batch, the manifest's: the compiler takes no free sizes."""
    dims = next(info for info in graph.input if info.name == wanted["name"]).type.tensor_type.shape.dim
    if all(dim.dim_value > 0 for dim in dims):
        return
    for dim, size in zip(dims, wanted["shape"], strict=True):
        if dim.dim_value <= 0:
            dim.dim_value = size
    del graph.value_info[:]  # sizes derived from the free one; computed again by the caller
    for info in graph.output:
        for dim in info.type.tensor_type.shape.dim:
            if dim.dim_value <= 0:
                dim.Clear()


def use_known_forms(model: Any) -> None:
    """Write what new PyTorch exporters emit in the form the compiler takes; the values stay the same.

    A mean over height and width becomes GlobalAveragePool. A Reshape loses
    `allowzero` if its shape has no zero.
    """
    onnx: Any = importlib.import_module("onnx")
    graph = model.graph
    known = onnx.shape_inference.infer_shapes(model).graph
    ranks = {i.name: len(i.type.tensor_type.shape.dim) for i in (*known.input, *known.value_info)}
    constants = {t.name: t for t in graph.initializer}
    constants |= {
        n.output[0]: n.attribute[0].t for n in graph.node if n.op_type == "Constant" and n.attribute[0].name == "value"
    }

    def numbers(name: str) -> "list[int] | None":
        return onnx.numpy_helper.to_array(constants[name]).ravel().tolist() if name in constants else None

    nodes: list[Any] = []
    for node in graph.node:
        attributes = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
        if node.op_type == "Reshape" and attributes.get("allowzero"):
            shape = numbers(node.input[1])
            if shape and 0 not in shape:
                kept = [a for a in node.attribute if a.name != "allowzero"]
                del node.attribute[:]
                node.attribute.extend(kept)
        if node.op_type == "ReduceMean" and ranks.get(node.input[0]) == 4:
            axes = attributes.get("axes") or (numbers(node.input[1]) if len(node.input) > 1 else None)
            if axes and sorted(axis % 4 for axis in axes) == [2, 3]:
                nodes += _average_pool(onnx.helper.make_node, node, keep=attributes.get("keepdims", 1) == 1)
                continue
        nodes.append(node)
    del graph.node[:]
    graph.node.extend(nodes)


def _average_pool(make_node: Any, node: Any, keep: bool) -> "list[Any]":
    source, target = node.input[0], node.output[0]
    if keep:
        return [make_node("GlobalAveragePool", [source], [target], name=node.name)]
    between = f"{target}_pooled"
    return [
        make_node("GlobalAveragePool", [source], [between], name=node.name),
        make_node("Flatten", [between], [target], name=f"{node.name}_flat", axis=1),
    ]


def emulate(config: "dict[str, Any]") -> "dict[str, Any]":
    """The first inputs through the artifacts in host emulation and through the plain CPU provider."""
    runtime: Any = importlib.import_module("onnxruntime")
    options = {"tidl_tools_path": os.environ["TIDL_TOOLS_PATH"], "artifacts_folder": str(ARTIFACTS)}
    plain = runtime.InferenceSession(MODEL, providers=[CPU])
    emulated = runtime.InferenceSession(MODEL, providers=["TIDLExecutionProvider", CPU], provider_options=[options, {}])
    runs: list[tuple[list[Any], list[Any]]] = []
    for tensor in itertools.islice(_inputs(config), EMULATED_INPUTS):
        feed = {config["input"]["name"]: tensor}
        runs.append((plain.run(None, feed), emulated.run(None, feed)))
    outputs = [
        {"name": info.name, **_compare([(expected[index], actual[index]) for expected, actual in runs])}
        for index, info in enumerate(plain.get_outputs())
    ]
    return {
        "inputs": len(runs),
        "outputs": outputs,
        "detections": compare_detections(runs, config["output"]),
        "same_pixels": same_pixels(runs) if config["output"] == "class_map" else None,
    }


def _compare(pairs: "list[tuple[Any, Any]]") -> "dict[str, Any]":
    """The lowest correlation over the inputs; None if one of them has none."""
    numpy: Any = importlib.import_module("numpy")
    same_shape = all(expected.shape == actual.shape for expected, actual in pairs)
    if not same_shape or pairs[0][0].size < 2:
        return {"same_shape": same_shape, "correlation": None}
    values = [float(numpy.corrcoef(expected.ravel(), actual.ravel())[0, 1]) for expected, actual in pairs]
    # NaN (not equal to itself): a constant output.
    return {"same_shape": True, "correlation": round(min(values), 4) if all(v == v for v in values) else None}


def compare_detections(
    runs: "list[tuple[list[Any], list[Any]]]", layout: "str | None" = None
) -> "dict[str, int] | None":
    """For models that return boxes [n, x1 y1 x2 y2 score] and labels [n], or `layout` boxes_points; None for others.

    The accelerator suppresses overlapping boxes and fills up to a fixed number
    of rows, so rows cannot be compared one by one. A box scored CONFIDENT or
    higher on one side counts as found if the other side has a box of the same
    label, scored half that or higher, with an overlap (IoU) of 0.5 or more, and
    if most of its confident points are at the same place there.
    """
    counts = {"cpu": 0, "cpu_found": 0, "emulated": 0, "emulated_found": 0}
    for expected, actual in runs:
        sides: list[list[list[float]]] = []
        for output in (expected, actual):
            if layout == "boxes_points":
                sides.append(output[0].reshape(-1, output[0].shape[-1]).tolist())
                continue
            if len(output) == 2 and output[0].ndim == 3 and len(output[0]) == 1:
                output = [output[0][0], output[1]]  # some exporters keep the batch
            if len(output) != 2 or output[0].ndim != 2 or output[0].shape[1] != 5 or output[1].size != len(output[0]):
                return None
            labels = output[1].ravel().tolist()
            sides.append([[*box, label] for box, label in zip(output[0].tolist(), labels, strict=True)])
        for side, own, other in (("cpu", *sides), ("emulated", *sides[::-1])):
            confident = [box for box in own if box[4] >= CONFIDENT]
            counts[side] += len(confident)
            counts[f"{side}_found"] += sum(any(_same_object(box, found) for found in other) for box in confident)
    return counts


def same_pixels(runs: "list[tuple[list[Any], list[Any]]]") -> float:
    """Share of the pixels with the same class on both sides, in the worst run."""

    def classes(output: Any) -> Any:
        return output.argmax(axis=1) if output.shape[1] > 1 else output[:, 0]

    return round(min(float((classes(cpu[0]) == classes(other[0])).mean()) for cpu, other in runs), 4)


def _same_object(box: "list[float]", other: "list[float]") -> bool:
    width = min(box[2], other[2]) - max(box[0], other[0])
    height = min(box[3], other[3]) - max(box[1], other[1])
    if box[5] != other[5] or other[4] < CONFIDENT / 2 or width <= 0 or height <= 0:
        return False
    areas = [(b[2] - b[0]) * (b[3] - b[1]) for b in (box, other)]
    if width * height / (sum(areas) - width * height) < 0.5:
        return False
    near = (NEAR_POINT * (box[3] - box[1])) ** 2
    points = [index for index in range(6, len(box), 3) if box[index + 2] >= CONFIDENT]
    same = [(box[i] - other[i]) ** 2 + (box[i + 1] - other[i + 1]) ** 2 <= near for i in points]
    return 2 * sum(same) >= len(same)


def _inputs(config: "dict[str, Any]") -> "Iterator[Any]":
    """The calibration images, or random pixels from a fixed seed; both preprocessed as the manifest says."""
    preprocess: Any = importlib.import_module("preprocess")
    spec, settings = config["input"], config["preprocessing"]
    for name in config["images"]:
        yield preprocess.load_image(f"/images/{name}", spec, settings)
    generator: Any = importlib.import_module("numpy").random.default_rng(0)
    for _ in range(config["random_calibration"]):
        pixels = generator.integers(0, 256, spec["shape"])
        yield preprocess.normalize(pixels, spec["dtype"], settings["mean"], settings["scale"])


def _offload() -> "dict[str, Any]":
    """Counts from the compiler's own files: allowedNode.txt is, per subgraph, a node count and that many ids."""
    numbers = [int(word) for word in (ARTIFACTS / "allowedNode.txt").read_text().split()]
    subgraphs, position, offloaded = numbers[0], 1, 0
    for _ in range(subgraphs):
        offloaded += numbers[position]
        position += numbers[position] + 1
    fields = (line.split("=", 1) for line in (ARTIFACTS / "onnxrtMetaData.txt").read_text().splitlines() if "=" in line)
    return {"nodes": int(dict(fields)["numGraphNodes"]), "offloaded": offloaded, "subgraphs": subgraphs}


def main() -> None:
    commands = {"check": check, "compile": compile_model, "emulate": emulate}
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=sorted(commands))
    parser.add_argument("config", nargs="?", default="{}", help="JSON object")
    args = parser.parse_args()
    RESULT.write_text(json.dumps(commands[args.command](json.loads(args.config))), encoding="utf-8")


if __name__ == "__main__":
    main()
