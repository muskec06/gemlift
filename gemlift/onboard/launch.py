# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Start run.py the way this board needs it: its environment file, and root if asked for."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from gemlift.onboard.artifact import ArtifactError, read_record
from gemlift.onboard.profile import PROFILE_NAME, boards_dir, read_profile, text_at
from gemlift.onboard.run import RECORD

# $1: folder with gemlift, $2: environment file, $3: seconds, rest: arguments of run.py.
# Root must not leave files behind that the normal user cannot read or delete.
SCRIPT = """umask 022
lib=$1 env=$2 limit=$3; shift 3
if [ -f "$env" ]; then . "$env"; fi
PYTHONPATH="$lib${PYTHONPATH:+:$PYTHONPATH}" exec timeout --kill-after=10 "$limit" \\
  python3 -B -m gemlift.onboard.run "$@"
"""
LOG = "log.txt"
LIMIT_S = 300
TIMED_OUT = 124
COLOUR = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
VENDOR_ERROR = re.compile(r"\b(error|failed)\b", re.IGNORECASE)


class RunError(Exception):
    """The model did not run, or the records of the run contradict each other."""


def log_lines(out: Path) -> "list[str]":
    """The log of the last run without empty lines and terminal colours."""
    text = (out / LOG).read_text(encoding="utf-8", errors="replace")
    return [line.strip() for line in COLOUR.sub("", text).splitlines() if line.strip()]


def launch(
    folder: Path,
    out: Path,
    inputs: "Path | None" = None,
    sudo: bool = False,
    root: Path = Path("/"),
    repeat: int = 0,
    warmup: int = 5,
    password: "str | None" = None,
) -> "dict[str, Any]":
    """run.json's content. `password` is for sudo; without it sudo asks on the terminal.

    Everything the vendor libraries print goes to log.txt in `out`."""
    board = str(read_record(folder)["board"])
    env_file = text_at(read_profile(boards_dir() / board / PROFILE_NAME), "checks", "env_file")
    lib = Path(__file__).resolve().parents[2]
    command = ["bash", "-c", SCRIPT, "gemlift-run", str(lib), str(root / env_file.lstrip("/")), str(LIMIT_S)]
    command += [str(folder.resolve()), "--out", str(out.resolve()), "--root", str(root)]
    command += ["--repeat", str(repeat), "--warmup", str(warmup)]
    if inputs is not None:
        command += ["--inputs", str(inputs.resolve())]
    with (out / LOG).open("w", encoding="utf-8") as log:
        if sudo:
            command = ["sudo", *([] if password is None else ["-S", "-p", ""]), *command]
        given = None if password is None else f"{password}\n".encode()
        result = subprocess.run(command, input=given, stdout=log, stderr=subprocess.PIPE)
        errors = result.stderr.decode(errors="replace")
        log.write(errors)
    if result.returncode == TIMED_OUT:
        raise RunError(f"stopped after {LIMIT_S} s without a result")
    if result.returncode != 0:
        lines = [line for line in errors.strip().splitlines() if line.strip()]
        ours = [line for line in lines if line.startswith("error: ")]
        reason = (ours or lines or [f"exit code {result.returncode}"])[-1]
        vendor = next((line for line in log_lines(out) if VENDOR_ERROR.search(line) and line != reason), None)
        raise RunError(reason + (f" | first error in the log: {vendor}" if vendor else ""))
    answer: dict[str, Any] = json.loads((out / RECORD).read_text(encoding="utf-8"))
    return answer


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="launch")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sudo", action="store_true")
    parser.add_argument("--password-stdin", action="store_true", help="read the password for sudo from standard input")
    parser.add_argument("--repeat", type=int, default=0)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--root", type=Path, default=Path("/"), help="another file system root, for tests")
    args = parser.parse_args(argv)
    try:
        password = sys.stdin.readline().rstrip("\n") if args.password_stdin else None
        launch(args.folder, args.out, args.inputs, args.sudo, args.root, args.repeat, args.warmup, password)
    except (ArtifactError, RunError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
