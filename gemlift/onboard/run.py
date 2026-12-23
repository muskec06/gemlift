# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run a deployed model and say from the runtime's records where it ran.

Standard library plus the numpy of the board image. The vendor runtime comes
from the board's backend: gemlift/backends/<backend>/board_runtime.py has a class
Session(folder, work) with `version`, `outputs`, `run(inputs)` and `close()`;
with work=None it keeps no profile and is used for timing.
"""

import argparse
import importlib
import importlib.util
import json
import os
import resource
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from gemlift.onboard.artifact import ArtifactError, read_record
from gemlift.onboard.doctor import detect_board, diagnose
from gemlift.onboard.profile import PROFILE_NAME, boards_dir, read_profile, text_at

RECORD = "run.json"
VERSIONS = ("os", "image", "kernel", "sdk")
RUNTIME_NAME = "board_runtime.py"


def placement(expected: int, parts: "list[dict[str, float]]", nodes: "dict[str, int]", on_board: bool) -> str:
    """accelerator | accelerator+cpu | cpu | emulation.

    `expected`: accelerated parts the compiler made; `parts`: per run, the
    milliseconds of each part. Raises RuntimeError if the records disagree.
    """
    ran = {sum(milliseconds > 0 for milliseconds in run.values()) for run in parts}
    if ran == {0} and nodes["accelerator"] == 0:
        return "cpu"
    if ran != {expected} or nodes["accelerator"] != expected * len(parts):
        raise RuntimeError(
            f"compiled for {expected} accelerated parts, but the runs show {sorted(ran)} "
            f"and {nodes['accelerator']} accelerator calls in {len(parts)} runs"
        )
    if not on_board:
        return "emulation"
    return "accelerator+cpu" if nodes["cpu"] else "accelerator"


def load_runtime(board: str) -> Any:
    """Loaded by path: importing the backend's package would need the PC's dependencies."""
    backend = text_at(read_profile(boards_dir() / board / PROFILE_NAME), "accelerator", "backend")
    path = Path(__file__).resolve().parents[1] / "backends" / backend / RUNTIME_NAME
    spec = importlib.util.spec_from_file_location("board_runtime", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"{path}: cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def random_input(spec: "dict[str, Any]") -> Any:
    """Random pixels without preprocessing: proves that the model runs, says nothing about its answers."""
    numpy: Any = importlib.import_module("numpy")
    low, high = (-128, 128) if spec["dtype"] == "int8" else (0, 256)
    return numpy.random.default_rng(0).integers(low, high, spec["shape"]).astype(spec["dtype"])


def time_model(session: Any, inputs: "dict[str, Any]", repeat: int, warmup: int) -> "dict[str, Any]":
    """Milliseconds of `repeat` runs after `warmup` uncounted ones, from calling the runtime to having the outputs."""
    samples: dict[str, list[float]] = {"latency_ms": [], "accelerator_ms": [], "cpu_ms": []}
    for number in range(-warmup, repeat):
        cpu, start = time.process_time_ns(), time.perf_counter_ns()
        _, parts = session.run(inputs)
        end, cpu_end = time.perf_counter_ns(), time.process_time_ns()
        if number >= 0:
            samples["latency_ms"].append((end - start) / 1e6)
            samples["accelerator_ms"].append(sum(parts.values()))
            samples["cpu_ms"].append((cpu_end - cpu) / 1e6)
    # Linux: kilobytes, the highest value since the process started.
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    return {"warmup": warmup, "samples": samples, "peak_memory_mb": peak}


def run_model(
    folder: Path, inputs: "list[Path]", out: "Path | None", root: Path = Path("/"), repeat: int = 0, warmup: int = 5
) -> "dict[str, Any]":
    """Run once per input file (.npy), or once with random input. Writes <input>.<n>.npy per output into `out`.

    With `repeat`, time the first input that many times, in a session without profiling.
    """
    record = read_record(folder)
    board = detect_board(root)
    if board is not None and board != record["board"]:
        raise ArtifactError(f"{folder}: made for {record['board']}, this is {board}")
    items = diagnose(record["board"], root)[2] if board else []
    numpy: Any = importlib.import_module("numpy")
    runtime = load_runtime(record["board"])
    spec = record["input"]
    parts: list[dict[str, float]] = []
    first: Any = None
    timing: dict[str, Any] | None = None
    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        session = runtime.Session(folder, Path(work))
        for path in inputs or [None]:
            tensor = random_input(spec) if path is None else numpy.load(path, allow_pickle=False)
            if list(tensor.shape) != spec["shape"] or str(tensor.dtype) != spec["dtype"]:
                raise ValueError(f"{path}: {tensor.dtype}{list(tensor.shape)}, the model takes {spec}")
            first = tensor if first is None else first
            outputs, milliseconds = session.run({spec["name"]: tensor})
            parts.append(milliseconds)
            if out is not None:
                for index, output in enumerate(outputs):
                    numpy.save(out / f"{path.stem if path else 'random'}.{index}.npy", output)
        nodes = session.close()
    if repeat:
        del session  # two sessions at once would count twice in the peak memory
        session = runtime.Session(folder, None)
        timing = time_model(session, {spec["name"]: first}, repeat, warmup)
    return {
        "name": record["name"],
        "key": record["key"],
        "model_sha256": record["model_sha256"],
        "board": board,
        "versions": {item.name: item.value for item in items if item.name in VERSIONS},
        "user": "root" if os.geteuid() == 0 else "normal",
        "runtime": session.version,
        "ran_on": placement(record["result"]["subgraphs"], parts, nodes, board is not None),
        "runs": len(parts),
        "input": "files" if inputs else "random",
        "outputs": session.outputs,
        "node_runs": nodes,
        "accelerator_ms": parts,
        "timing": timing,
    }


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="run", description="Run a deployed model.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--inputs", type=Path, help="folder with .npy files; default: one random input")
    parser.add_argument("--out", type=Path, required=True, help=f"existing folder for the outputs and {RECORD}")
    parser.add_argument("--repeat", type=int, default=0, help="time this many runs of the first input")
    parser.add_argument("--warmup", type=int, default=5, help="runs before the timed ones, not counted")
    parser.add_argument("--root", type=Path, default=Path("/"), help="another file system root, for tests")
    args = parser.parse_args(argv)
    try:
        inputs = sorted(args.inputs.glob("*.npy")) if args.inputs else []
        if args.inputs and not inputs:
            raise ValueError(f"{args.inputs}: no .npy files")
        record = run_model(args.folder, inputs, args.out, args.root, args.repeat, args.warmup)
    except Exception as exc:  # the vendor runtime raises many types; the caller needs the reason, not a traceback
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    (args.out / RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
