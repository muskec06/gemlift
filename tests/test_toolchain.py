# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import io
import json
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest
import yaml

from gemlift.backends import get_backend
from gemlift.backends.base import ToolchainError
from gemlift.backends.tidl import toolchain
from gemlift.backends.vendor import VendorSet
from gemlift.download import FetchError

ROOT = Path(__file__).resolve().parent.parent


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
    listing.write_text(yaml.safe_dump({"backend": "tidl", "release": "1", "license_note": "n", "files": files}))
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
    assert [mount.endswith(",readonly") for mount in mounts] == [True, True, False]
    assert command[-4:] == [toolchain.image_tag(), "python", "/worker.py", "check"]


@pytest.mark.parametrize(
    ("code", "stdout", "message"),
    [(1, "", r"failed \(1\): boom"), (0, "", "no output"), (0, "text", "unexpected"), (0, "[1]", "unexpected")],
)
def test_worker_errors(
    vendor: VendorSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int, stdout: str, message: str
) -> None:
    def docker(arguments: list[str]) -> "subprocess.CompletedProcess[str]":
        return subprocess.CompletedProcess(arguments, code if arguments[0] == "run" else 0, stdout, "boom")

    monkeypatch.setattr(toolchain, "_docker", docker)
    with pytest.raises(ToolchainError, match=message):
        toolchain.run_worker(tmp_path / "vendor", ["check"], log=tmp_path / "log")
    assert "boom" in (tmp_path / "log").read_text()


def test_missing_compiler_is_an_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    answer = {"onnxruntime": "1", "providers": ["CPUExecutionProvider"]}
    monkeypatch.setattr("gemlift.backends.tidl.run_worker", lambda *_: json.loads(json.dumps(answer)))
    with pytest.raises(ToolchainError, match="found: CPUExecutionProvider"):
        get_backend("tidl").check_tools(tmp_path)


def docker_runs() -> bool:
    return bool(shutil.which("docker")) and not subprocess.run(["docker", "info"], capture_output=True).returncode


@pytest.mark.slow
@pytest.mark.skipif(not docker_runs(), reason="Docker daemon not running")
def test_real_container_offers_the_compiler() -> None:
    vendor = get_backend("tidl").vendor()
    for file in vendor.list.files:
        vendor.fetch(file, ROOT / "vendor")
    assert "TIDLCompilationProvider" in get_backend("tidl").check_tools(ROOT / "vendor")
