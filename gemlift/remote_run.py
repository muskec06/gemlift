# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run a deployed model on the board from the PC and bring the outputs back."""

import importlib
import io
import json
import os
import shlex
import tarfile
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO, Any

from gemlift.deploy import DeployError, Remote, code_archive, deploy, lib_folder, remote_folder
from gemlift.onboard.artifact import read_record
from gemlift.onboard.run import RECORD
from gemlift.preprocess import open_upright, prepare
from gemlift.tiles import WHOLE, Tiles, cut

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
    ask_password: "Callable[[], str] | None" = None,
    tiles: Tiles = WHOLE,
) -> "dict[str, Any]":
    """run.json's content; with `repeat` also timings of the first input.

    Deploys first if needed. `out` receives the outputs, run.json and log.txt.
    `ask_password` is called if sudo on the board wants a password.
    """
    record = read_record(folder)
    deploy(folder, remote, root)
    lib = lib_folder(code_archive(record["board"]))
    password = None
    if sudo and not _sudo_is_free(remote):
        if ask_password is None:
            raise DeployError(f"sudo on {remote.host} wants a password")
        password = ask_password()
        if "\n" in password:
            raise DeployError("the password has a line break")
    times = ["--repeat", str(repeat), "--warmup", str(warmup)]
    arguments = [remote_folder(record), "--root", root, *times, *(["--sudo"] if sudo else [])]
    given = "" if password is None else 'printf "%s\\n" "$secret" | '
    arguments += [] if password is None else ["--password-stdin"]
    inputs = '--inputs "$work/in"' if images else ""
    script = (
        f"{'IFS= read -r secret; ' if password is not None else ''}"
        'work=$(mktemp -d "$PWD/run.XXXXXX"); trap \'rm -rf "$work"\' EXIT; '
        'mkdir "$work/in" "$work/out"; tar -xf - -C "$work/in"; '
        f"{given}PYTHONPATH={lib} python3 -m gemlift.onboard.launch {shlex.join(arguments)} "
        f'{inputs} --out "$work/out"; '
        f'printf "\\n%s\\n" {shlex.quote(MARKER.decode().strip())}; tar -cf - -C "$work/out" .'
    )
    with _stream(in_memory=password is not None) as stream:
        if password is not None:
            stream.write(f"{password}\n".encode())
        with tarfile.open(fileobj=stream, mode="w") as archive:
            for name, tensor in input_tensors(record, images, tiles):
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


def _sudo_is_free(remote: Remote) -> bool:
    with open(os.devnull, "rb") as nothing:
        answer = remote.run("if sudo -n true 2>/dev/null; then echo; echo free; fi", nothing)
    return answer.splitlines()[-1:] == [b"free"]


def _stream(in_memory: bool) -> "IO[bytes]":
    """What ssh reads. A password must not reach the disk."""
    return open(os.memfd_create("gemlift"), "w+b") if in_memory else tempfile.TemporaryFile()


def input_tensors(record: "dict[str, Any]", images: "list[Path]", tiles: Tiles = WHOLE) -> "Iterator[tuple[str, Any]]":
    """File name and preprocessed tensor per tile of each image, numbered in the order of `images`."""
    index = 0
    for image in images:
        for part in cut(open_upright(str(image)), tiles):
            yield f"{index:04d}-{image.stem}.npy", prepare(part, record["input"], record["preprocessing"])
            index += 1


def _npy(tensor: Any) -> bytes:
    numpy: Any = importlib.import_module("numpy")
    buffer = io.BytesIO()
    numpy.save(buffer, tensor)
    return buffer.getvalue()
