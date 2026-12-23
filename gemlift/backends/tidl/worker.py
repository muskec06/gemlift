# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Runs inside the container (Python 3.10, see container/requirements.txt); imports nothing from gemlift.

The vendor libraries print to stdout until the process ends, so the result
goes to /result/result.json. Paths: /model.onnx (in), /out (artifact folder).
"""

import argparse
import importlib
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


def check(_: "dict[str, Any]") -> "dict[str, Any]":
    runtime: Any = importlib.import_module("onnxruntime")
    return {"onnxruntime": runtime.__version__, "providers": list(runtime.get_available_providers())}


def compile_model(config: "dict[str, Any]") -> "dict[str, Any]":
    onnx: Any = importlib.import_module("onnx")
    runtime: Any = importlib.import_module("onnxruntime")
    # The compiler needs the shape of every tensor inside the model file.
    onnx.save(onnx.shape_inference.infer_shapes(onnx.load(SOURCE)), MODEL)
    ARTIFACTS.mkdir()
    options = {
        "tidl_tools_path": os.environ["TIDL_TOOLS_PATH"],
        "artifacts_folder": str(ARTIFACTS),
        **config["options"],
    }
    session = runtime.InferenceSession(
        MODEL, providers=["TIDLCompilationProvider", CPU], provider_options=[options, {}]
    )
    for tensor in _random_inputs(config, config["random_calibration"]):
        session.run(None, {config["input"]["name"]: tensor})
    del session  # writes the last files
    shutil.rmtree(ARTIFACTS / "tempDir", ignore_errors=True)
    return _offload()


def emulate(config: "dict[str, Any]") -> "dict[str, Any]":
    """One input through the artifacts in host emulation and through the plain CPU provider."""
    numpy: Any = importlib.import_module("numpy")
    runtime: Any = importlib.import_module("onnxruntime")
    options = {"tidl_tools_path": os.environ["TIDL_TOOLS_PATH"], "artifacts_folder": str(ARTIFACTS)}
    feed = {config["input"]["name"]: next(_random_inputs(config, 1))}
    plain = runtime.InferenceSession(MODEL, providers=[CPU])
    emulated = runtime.InferenceSession(MODEL, providers=["TIDLExecutionProvider", CPU], provider_options=[options, {}])
    outputs: list[dict[str, Any]] = []
    pairs = zip(plain.get_outputs(), plain.run(None, feed), emulated.run(None, feed), strict=True)
    for info, expected, actual in pairs:
        correlation = None
        if expected.shape == actual.shape and expected.size > 1:
            value = float(numpy.corrcoef(expected.ravel(), actual.ravel())[0, 1])
            correlation = round(value, 4) if value == value else None  # NaN: a constant output
        outputs.append({"name": info.name, "same_shape": expected.shape == actual.shape, "correlation": correlation})
    return {"outputs": outputs}


def _random_inputs(config: "dict[str, Any]", count: int) -> "Iterator[Any]":
    """Fixed seed: the same model and count give the same tensors. Values are pixel values, preprocessed."""
    numpy: Any = importlib.import_module("numpy")
    spec, generator = config["input"], numpy.random.default_rng(0)
    for _ in range(count):
        pixels = generator.integers(0, 256, spec["shape"]).astype("float32")
        if spec["dtype"] == "float32":
            pixels = (pixels - config["mean"]) * config["scale"]
        elif spec["dtype"] == "int8":
            pixels -= 128
        yield pixels.astype(spec["dtype"])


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
