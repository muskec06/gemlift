# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Runs inside the container in place of worker.py: a compiled model on .npy inputs, on this PC.

Kept apart from worker.py, whose content is part of every artifact's key.
Paths: /model (artifact folder), /inputs, /outputs.
"""

import argparse
import importlib
import json
import os
from pathlib import Path
from typing import Any

CPU = "CPUExecutionProvider"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("place", choices=("cpu", "emulation"))
    parser.add_argument("input", help="name of the model's input")
    args = parser.parse_args()
    numpy: Any = importlib.import_module("numpy")
    runtime: Any = importlib.import_module("onnxruntime")
    providers: list[Any] = [CPU]
    if args.place == "emulation":
        options = {"tidl_tools_path": os.environ["TIDL_TOOLS_PATH"], "artifacts_folder": "/model/tidl"}
        providers = [("TIDLExecutionProvider", options), CPU]
    session = runtime.InferenceSession("/model/model.onnx", providers=providers)
    if session.get_providers()[0] != (providers[0] if args.place == "cpu" else providers[0][0]):
        raise RuntimeError(f"asked for {args.place}, the runtime offers {session.get_providers()}")
    paths = sorted(Path("/inputs").glob("*.npy"))
    for path in paths:
        for index, output in enumerate(session.run(None, {args.input: numpy.load(path)})):
            numpy.save(f"/outputs/{path.stem}.{index}.npy", output)
    result = {"runs": len(paths), "runtime": f"ONNX Runtime {runtime.__version__}"}
    Path("/result/result.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main()
