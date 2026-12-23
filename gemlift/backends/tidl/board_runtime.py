# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Runs ON THE BOARD; imports nothing from gemlift.

Standard library plus the ONNX Runtime of the board image (D-033). gemlift's
runner calls it; see gemlift/onboard/run.py for the interface.
"""

import importlib
import json
import os
from pathlib import Path
from typing import Any

ACCELERATOR = "TIDLExecutionProvider"
CPU = "CPUExecutionProvider"
PREFIX, START, END = "ts:subgraph_", "_proc_start", "_proc_end"


class Session:
    def __init__(self, folder: Path, work: "Path | None") -> None:
        """`folder`: the deployed model. `work`: where the runtime writes its profile; None: no profile, no close()."""
        runtime: Any = importlib.import_module("onnxruntime")
        if ACCELERATOR not in runtime.get_available_providers():
            raise RuntimeError(f"this ONNX Runtime ({runtime.__version__}) has no {ACCELERATOR}")
        settings = runtime.SessionOptions()
        if work is not None:
            settings.enable_profiling = True
            settings.profile_file_prefix = str(work / "profile")
        options = {
            "tidl_tools_path": os.environ.get("TIDL_TOOLS_PATH", ""),
            "artifacts_folder": str(folder / "tidl"),
        }
        self.version = f"ONNX Runtime {runtime.__version__}"
        self._session = runtime.InferenceSession(
            str(folder / "model.onnx"), settings, providers=[ACCELERATOR, CPU], provider_options=[options, {}]
        )
        self.outputs: list[str] = [output.name for output in self._session.get_outputs()]

    def run(self, inputs: "dict[str, Any]") -> "tuple[list[Any], dict[str, float]]":
        """Outputs, and per accelerated part of the model the milliseconds the accelerator reports for this run."""
        outputs = self._session.run(None, inputs)
        return outputs, accelerator_ms(self._session.get_TI_benchmark_data())

    def close(self) -> "dict[str, int]":
        """End the session; number of node runs per place, from the runtime's profile."""
        path = Path(self._session.end_profiling())
        nodes = node_runs(json.loads(path.read_text(encoding="utf-8")))
        path.unlink()
        return nodes


def accelerator_ms(stamps: "dict[str, int]") -> "dict[str, float]":
    """Keys look like ts:subgraph_<id>_proc_start, values are nanoseconds."""
    result: dict[str, float] = {}
    for key in sorted(stamps):
        if key.startswith(PREFIX) and key.endswith(START):
            part = key[len(PREFIX) : -len(START)]
            result[part] = (int(stamps.get(f"{PREFIX}{part}{END}", 0)) - int(stamps[key])) / 1e6
    return result


def node_runs(events: "list[dict[str, Any]]") -> "dict[str, int]":
    counts = {"accelerator": 0, "cpu": 0}
    for event in events:
        if event.get("cat") == "Node" and event["name"].endswith("_kernel_time"):
            counts["accelerator" if event["args"]["provider"] == ACCELERATOR else "cpu"] += 1
    return counts
