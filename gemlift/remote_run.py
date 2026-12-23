# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run a deployed model on the board from the PC and bring the outputs back."""

import importlib
import io
import json
import shlex
import tarfile
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from gemlift.deploy import DeployError, Remote, code_archive, deploy, lib_folder, remote_folder
from gemlift.onboard.artifact import read_record
from gemlift.onboard.run import RECORD
from gemlift.preprocess import load_image

# A login script may print to standard output; the archive starts after this line.
MARKER = b"\n--gemlift-outputs--\n"


def run_on_board(
    folder: Path,
    remote: Remote,
    images: "list[Path]",
    out: Path,
    sudo: bool = False,
    root: str = "/",
    repeat: int = 0,
    warmup: int = 5,
) -> "dict[str, Any]":
    """run.json's content; with `repeat` also timings of the first input.

    Deploys first if needed. `out` receives the outputs, run.json and log.txt.
    """
    record = read_record(folder)
    deploy(folder, remote, root)
    lib = lib_folder(code_archive(record["board"]))
    times = ["--repeat", str(repeat), "--warmup", str(warmup)]
    arguments = [remote_folder(record), "--root", root, *times, *(["--sudo"] if sudo else [])]
    inputs = '--inputs "$work/in"' if images else ""
    script = (
        'work=$(mktemp -d "$PWD/run.XXXXXX"); trap \'rm -rf "$work"\' EXIT; '
        'mkdir "$work/in" "$work/out"; tar -xf - -C "$work/in"; '
        f"PYTHONPATH={lib} python3 -m gemlift.onboard.launch {shlex.join(arguments)} "
        f'{inputs} --out "$work/out"; '
        f'printf "\\n%s\\n" {shlex.quote(MARKER.decode().strip())}; tar -cf - -C "$work/out" .'
    )
    with tempfile.TemporaryFile() as stream:
        with tarfile.open(fileobj=stream, mode="w") as archive:
            for name, tensor in input_tensors(record, images):
                content = _npy(tensor)
                entry = tarfile.TarInfo(name)
                entry.size = len(content)
                archive.addfile(entry, io.BytesIO(content))
        stream.seek(0)
        _, found, returned = remote.run(script, stream).partition(MARKER)
    if not found:
        raise DeployError("the board sent no outputs")
    out.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(returned)) as archive:
        for member in archive:
            source = archive.extractfile(member) if member.isfile() else None
            if source is not None:
                (out / Path(member.name).name).write_bytes(source.read())  # plain files only, never outside `out`
    answer: dict[str, Any] = json.loads((out / RECORD).read_text(encoding="utf-8"))
    return answer


def input_tensors(record: "dict[str, Any]", images: "list[Path]") -> "Iterator[tuple[str, Any]]":
    """File name and preprocessed tensor per image; names sort in the order of `images`."""
    for index, image in enumerate(images):
        yield f"{index:04d}-{image.stem}.npy", load_image(str(image), record["input"], record["preprocessing"])


def _npy(tensor: Any) -> bytes:
    numpy: Any = importlib.import_module("numpy")
    buffer = io.BytesIO()
    numpy.save(buffer, tensor)
    return buffer.getvalue()
