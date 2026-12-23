# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Copy a compiled model to the board with the PC's own ssh.

On the board everything lives under ~/.gemlift: gemlift's on-board code in
lib/<hash>/ and models in artifacts/<name>/<key>/. Nothing is installed.
"""

import hashlib
import io
import json
import shlex
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

from gemlift.backends import get_backend
from gemlift.board import load_profile
from gemlift.onboard.artifact import read_record
from gemlift.onboard.profile import PROFILE_NAME, boards_dir
from gemlift.onboard.run import RUNTIME_NAME

PACKAGE = Path(__file__).resolve().parent
CONNECT_TIMEOUT_S = 15


class DeployError(Exception):
    """The board could not be reached or refused the model."""


@dataclass(frozen=True)
class Remote:
    host: str
    user: str

    def __post_init__(self) -> None:
        for value in (self.host, self.user):
            if not value or value.startswith("-") or any(c.isspace() or c == "@" for c in value):
                raise DeployError(f"not a host or user name: '{value}'")

    def run(self, script: str, stdin: IO[bytes]) -> bytes:
        """Run a shell script in ~/.gemlift on the board; returns its standard output."""
        script = f"set -e; umask 077; mkdir -p ~/.gemlift; cd ~/.gemlift; {script}"
        command = ["ssh", "-o", f"ConnectTimeout={CONNECT_TIMEOUT_S}", "--", f"{self.user}@{self.host}"]
        try:
            result = subprocess.run([*command, f"sh -c {shlex.quote(script)}"], stdin=stdin, capture_output=True)
        except FileNotFoundError as exc:
            raise DeployError("ssh not found; install the OpenSSH client") from exc
        if result.returncode != 0:
            lines = result.stderr.decode(errors="replace").strip().splitlines()[-5:]
            raise DeployError(f"{self.user}@{self.host}: exit code {result.returncode}: " + "\n".join(lines))
        return result.stdout


def onboard_files(board: str) -> dict[str, Path]:
    """gemlift's on-board code, the board's backend runtime and the profiles, by path below a library folder."""
    files = {f"gemlift/onboard/{path.name}": path for path in (PACKAGE / "onboard").glob("*.py")}
    backend = load_profile(board).accelerator.backend
    files[f"gemlift/backends/{backend}/{RUNTIME_NAME}"] = get_backend(backend).board_runtime()
    files["gemlift/__init__.py"] = PACKAGE / "__init__.py"
    for path in boards_dir().glob(f"*/{PROFILE_NAME}"):
        files[f"gemlift/_boards/{path.parent.name}/{PROFILE_NAME}"] = path
    return files


def code_archive(board: str) -> bytes:
    """The same bytes for the same files."""
    files = onboard_files(board)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name in sorted(files):
            content = files[name].read_bytes()
            entry = tarfile.TarInfo(name)
            entry.size = len(content)
            archive.addfile(entry, io.BytesIO(content))
    return buffer.getvalue()


def lib_folder(code: bytes) -> str:
    """Relative to ~/.gemlift. Also a valid PYTHONPATH there."""
    return f"lib/{hashlib.sha256(code).hexdigest()[:16]}"


def remote_folder(record: "dict[str, Any]") -> str:
    """Relative to ~/.gemlift."""
    return f"artifacts/{record['name']}/{record['key']}"


def deploy(folder: Path, remote: Remote, root: str = "/") -> bool:
    """Returns False if the board already had the model. `root`: file system root on the board, for tests."""
    record = read_record(folder)
    code = code_archive(record["board"])
    lib, target = lib_folder(code), remote_folder(record)
    receive = [target, "--board", record["board"], "--sdk", record["sdk"], "--root", root]

    def call(command: str) -> str:
        return f"PYTHONPATH={lib} python3 -m gemlift.onboard.receive {shlex.join([command, *receive])}"

    with tempfile.TemporaryFile() as stream:
        stream.write(code)
        stream.seek(0)
        answer = _answer(remote.run(f"mkdir -p {lib}; tar -xf - --no-same-owner -C {lib}; {call('check')}", stream))
    if answer["present"]:
        return False
    part = shlex.quote(f"{target}.part")
    with tempfile.TemporaryFile() as stream:
        with tarfile.open(fileobj=stream, mode="w") as archive:
            archive.add(folder, arcname=".")
        stream.seek(0)
        unpack = f"rm -rf {part}; mkdir -p {part}; tar -xf - --no-same-owner -C {part}"
        _answer(remote.run(f"{unpack}; {call('accept')}", stream))
    return True


def _answer(output: bytes) -> "dict[str, Any]":
    """The board's last line; a login script may print others before it."""
    lines = output.decode(errors="replace").strip().splitlines()
    try:
        answer: dict[str, Any] = json.loads(lines[-1])
        refused = str(answer["refused"])
    except (IndexError, ValueError, TypeError, KeyError) as exc:
        raise DeployError(f"unexpected answer from the board: {lines[-1:]}") from exc
    if refused:
        raise DeployError(refused)
    return answer
