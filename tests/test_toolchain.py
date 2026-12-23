# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import io
import json
import os
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from typing import IO

import pytest
import yaml

from gemlift.backends import get_backend
from gemlift.backends.base import ToolchainError
from gemlift.backends.tidl import toolchain
from gemlift.backends.vendor import VendorSet
from gemlift.download import FetchError


@pytest.fixture
def vendor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> VendorSet:
    """Two tiny archives shaped like the vendor files, already recorded in tmp_path/vendor."""
    remote = tmp_path / "remote"
    remote.mkdir()
    with tarfile.open(remote / "t.tar.gz", "w:gz") as archive:
        info = tarfile.TarInfo("tidl_tools/version.txt")
        info.size = 1
        archive.addfile(info, io.BytesIO(b"1"))
    with zipfile.ZipFile(remote / "r.whl", "w") as wheel:
        wheel.writestr("onnxruntime/__init__.py", "")
    files = [{"name": p.name, "url": p.as_uri(), "purpose": "test"} for p in sorted(remote.iterdir())]
    listing = tmp_path / "vendor.yaml"
    listing.write_text(
        yaml.safe_dump({"backend": "tidl", "release": "1", "sdk": ["1"], "license_note": "n", "files": files})
    )
    result = VendorSet(listing)
    for file in result.list.files:
        result.record(file, tmp_path / "vendor")
    monkeypatch.setattr(toolchain, "vendor_set", lambda: result)
    return result


def test_unpack_once_and_again_after_a_change(vendor: VendorSet, tmp_path: Path) -> None:
    target = toolchain.unpack(vendor, tmp_path / "vendor")
    assert (target / "tidl_tools" / "version.txt").is_file()
    assert (target / "site" / "onnxruntime" / "__init__.py").is_file()
    (target / "marker").touch()
    toolchain.unpack(vendor, tmp_path / "vendor")
    assert (target / "marker").exists()
    (target / toolchain.STAMP).write_text("{}")
    toolchain.unpack(vendor, tmp_path / "vendor")
    assert not (target / "marker").exists()


def test_unpack_refuses_a_damaged_file(vendor: VendorSet, tmp_path: Path) -> None:
    vendor.path(vendor.list.files[0], tmp_path / "vendor").write_bytes(b"x")
    with pytest.raises(FetchError, match=r"r\.whl: damaged"):
        toolchain.unpack(vendor, tmp_path / "vendor")


def test_container_is_isolated(tmp_path: Path) -> None:
    command = toolchain.docker_command(tmp_path, {"/out": (tmp_path / "out", True)}, ["check"])
    assert command[command.index("--network") + 1] == "none"
    mounts = [command[i + 1] for i, word in enumerate(command) if word == "--mount"]
    assert [mount.endswith(",readonly") for mount in mounts] == [True, True, True, False]
    assert command[-4:] == [toolchain.image_tag(), "python", "/worker.py", "check"]


def result_folder(arguments: list[str]) -> Path:
    (mount,) = [word for word in arguments if word.endswith("target=/result")]
    return Path(mount.split("source=")[1].split(",")[0])


@pytest.mark.parametrize(("code", "writes"), [(1, True), (0, False)])
def test_worker_errors(
    vendor: VendorSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int, writes: bool
) -> None:
    def run(arguments: list[str], _: IO[bytes], err: IO[bytes]) -> int:
        if writes:
            (result_folder(arguments) / "result.json").write_text("{}")
        err.write(b"boom")
        return code

    monkeypatch.setattr(toolchain, "_docker", lambda arguments: subprocess.CompletedProcess(arguments, 0, "", ""))
    monkeypatch.setattr(toolchain, "_docker_run", run)
    with pytest.raises(ToolchainError, match=rf"'check' failed \({code}\): boom \(full log: "):
        toolchain.run_worker(tmp_path / "vendor", ["check"], log=tmp_path / "log")
    assert "boom" in (tmp_path / "log").read_text()


def test_endless_command_is_stopped(vendor: VendorSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def docker(arguments: list[str]) -> "subprocess.CompletedProcess[str]":
        calls.append(arguments)
        return subprocess.CompletedProcess(arguments, 0, "", "")

    def endless(arguments: list[str], out: IO[bytes], err: IO[bytes]) -> int:
        calls.append(arguments)
        out.write(b"table\n")
        out.flush()
        assert (tmp_path / "log").read_text() == "table\n"  # readable while the tools run
        err.write(b"last words")
        raise subprocess.TimeoutExpired(arguments, 1)

    monkeypatch.setattr(toolchain, "_docker", docker)
    monkeypatch.setattr(toolchain, "_docker_run", endless)
    with pytest.raises(ToolchainError, match=r"'check' stopped after 30 minutes \(full log: "):
        toolchain.run_worker(tmp_path / "vendor", ["check"], log=tmp_path / "log")
    assert (tmp_path / "log").read_text() == "table\nlast words"
    run = calls[-2]
    assert calls[-1] == ["kill", run[run.index("--name") + 1]]


def test_interrupted_command_stops_its_container(tmp_path: Path) -> None:
    """The real path: gemlift gets SIGTERM while the docker client waits."""
    calls = tmp_path / "calls"
    docker = tmp_path / "docker"
    docker.write_text(f'#!/bin/sh\necho "$@" >> {calls}\n[ "$1" != run ] || exec sleep 60\n')
    docker.chmod(0o755)
    code = (
        "import sys; from pathlib import Path; from gemlift.cli import app;"
        "from gemlift.backends.tidl import toolchain; toolchain.unpack = lambda *_: Path('/x');"
        "toolchain.ensure_image = lambda: None; sys.argv = ['gemlift', 'vendor', 'check']; app()"
    )
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    process = subprocess.Popen([sys.executable, "-c", code], env=env, stderr=subprocess.PIPE, text=True)
    deadline = time.monotonic() + 30
    while not (calls.exists() and calls.read_text()) and process.poll() is None and time.monotonic() < deadline:
        time.sleep(0.05)
    process.terminate()
    _, errors = process.communicate(timeout=30)
    assert process.returncode == 143, errors
    run, kill = calls.read_text().splitlines()
    assert kill == f"kill {run.split('--name ')[1].split()[0]}"


def test_missing_compiler_is_an_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    answer = {"onnxruntime": "1", "providers": ["CPUExecutionProvider"]}
    monkeypatch.setattr("gemlift.backends.tidl.run_worker", lambda *_: json.loads(json.dumps(answer)))
    with pytest.raises(ToolchainError, match="found: CPUExecutionProvider"):
        get_backend("tidl").check_tools(tmp_path)
