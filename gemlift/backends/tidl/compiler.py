# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Compile a model with the TIDL tools and check the result in host emulation."""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from gemlift.backends.base import CompileRequest, CompileResult, CpuNode, OutputCheck, ToolchainError
from gemlift.backends.tidl.toolchain import PREPROCESS, WORKER, image_tag, run_worker, vendor_set
from gemlift.model.graph import GraphError, following, with_outputs
from gemlift.model.manifest import BoxLimits

CALIBRATION_ITERATIONS = 10
COLOR = re.compile(r"\x1b\[[0-9;]*m")
CPU_ROW = re.compile(r"^\| *(\w+) *\| *(\S+) *\| *(.+?) *\|$", re.MULTILINE)
RESERVED = {"tidl_tools_path", "artifacts_folder", "advanced_options:calibration_frames"}
BOX_FILE = "object_detection:meta_layers_names_list"
DENIED = "deny_list:layer_name"
DENIED_REASON = "as specified in deny list"
CPU_TABLE = re.compile(r"^\| *Node *\| *Node Name *\| *Reason *\|$", re.MULTILINE)


def options(request: CompileRequest) -> dict[str, Any]:
    """Provider options, names as in the vendor's examples/osrt_python/README.md."""
    if reserved := sorted(RESERVED & {*request.options, *request.files}):
        raise ToolchainError(f"compile options set by gemlift itself: {', '.join(reserved)}")
    if request.cpu_from and DENIED in request.options:
        raise ToolchainError(f"set compile.cpu_from or compile.options '{DENIED}', not both")
    kept = {DENIED: ", ".join(_following(request))} if request.cpu_from else {}
    return {
        "tensor_bits": 8,
        "accuracy_level": 1,
        "debug_level": 0,
        # Data conversion on the accelerator. Without it the 8-bit compiler never ends if a part ends in a ReLU (D-055).
        "advanced_options:add_data_convert_ops": 3,
        "advanced_options:calibration_iterations": CALIBRATION_ITERATIONS,
        **request.options,
        **kept,
        **{name: _inside(path) for name, path in request.files.items()},
        "advanced_options:calibration_frames": len(request.images) or request.random_calibration,
    }


def _following(request: CompileRequest) -> list[str]:
    try:
        return following(request.model, request.cpu_from)
    except GraphError as exc:
        raise ToolchainError(f"compile.cpu_from: {exc}") from exc


def with_limits(text: str, limits: BoxLimits) -> str:
    """The vendor's description of the box step (prototxt) with other limits."""
    values = {"confidence_threshold": limits.min_score, "top_k": limits.candidates}
    for name, value in values.items():
        text, count = re.subn(rf"(?<!\w){name}:\s*[\w.+-]+", f"{name}: {value}", text)
        if count != 1:
            raise ToolchainError(f"detection.accelerator: '{name}' occurs {count} times in the file for the box step")
    return text


def _inside(path: Path) -> str:
    """Where an extra file is mounted in the container."""
    return f"/extra/{path.name}"


def compile_key(request: CompileRequest) -> dict[str, Any]:
    vendor = vendor_set()
    limits = {"box_limits": request.box_limits.model_dump()} if request.box_limits else {}
    output = {"output": request.output} if request.output else {}
    outputs = {"outputs": request.outputs} if request.outputs else {}
    return {
        **limits,
        **outputs,
        **output,
        "backend": "tidl",
        "release": vendor.list.release,
        "vendor": vendor.hashes,
        "image": image_tag(),
        "worker": hashlib.sha256(WORKER.read_bytes() + PREPROCESS.read_bytes()).hexdigest(),
        "options": options(request),
    }


def compile_model(request: CompileRequest, out: Path, vendor_dir: Path, log: Path) -> CompileResult:
    config = {
        "input": request.input.model_dump(),
        "options": options(request),
        "random_calibration": request.random_calibration,
        "preprocessing": request.preprocessing.model_dump(),
        "images": [image.name for image in request.images],
        "output": request.output,
    }
    arguments = json.dumps(config)
    model = request.model
    if request.outputs:
        model = log.with_suffix(".onnx")
        try:
            model.write_bytes(with_outputs(request.model, request.outputs))
        except GraphError as exc:
            raise ToolchainError(f"compile.outputs: {exc}") from exc
    mounts = {"/model.onnx": (model, False), "/out": (out, True)}
    mounts |= {_inside(path): (path, False) for path in request.files.values()}
    if request.box_limits:
        if BOX_FILE not in request.files:
            raise ToolchainError(f"detection.accelerator needs '{BOX_FILE}' in compile.files")
        original = request.files[BOX_FILE]
        changed = log.with_suffix(".prototxt")
        changed.write_text(with_limits(original.read_text(encoding="utf-8"), request.box_limits), encoding="utf-8")
        mounts[_inside(original)] = (changed, False)
    if request.images:
        mounts["/images"] = (request.images[0].parent, False)
    counts = run_worker(vendor_dir, ["compile", arguments], mounts, log)
    emulation_log = log.with_suffix(".emulation.log")
    emulation = run_worker(vendor_dir, ["emulate", arguments], mounts, emulation_log)
    return CompileResult(
        **counts,
        cpu_nodes=cpu_nodes(log.read_text(encoding="utf-8")),
        emulated_inputs=emulation["inputs"],
        detections=emulation["detections"],
        same_pixels=emulation.get("same_pixels"),
        emulation=tuple(OutputCheck(**output) for output in emulation["outputs"]),
    )


def cpu_nodes(log: str) -> tuple[CpuNode, ...]:
    """The compiler's table of nodes it left on the CPU, with its reasons. Empty if there is none."""
    text = COLOR.sub("", log)
    header = CPU_TABLE.search(text)
    if header is None:
        return ()
    rows = CPU_ROW.findall(text[header.end() :].partition("=====")[0])
    asked = "as the manifest asks"
    return tuple(
        CpuNode(op=op, name=name, reason=asked if DENIED_REASON in reason else reason) for op, name, reason in rows
    )
