# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run the vendor tools in a container built from pinned parts.

Vendor files are unpacked into vendor/tidl/<release>/unpacked/ and mounted
read-only. The container has no network and runs as the calling user.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path
from typing import Any

from gemlift.backends.base import ToolchainError
from gemlift.backends.vendor import VendorSet
from gemlift.download import FetchError

HERE = Path(__file__).resolve().parent
CONTEXT = HERE / "container"
WORKER = HERE / "worker.py"
TOOLS = "/vendor/tidl_tools"
STAMP = "unpacked.json"


def vendor_set() -> VendorSet:
    return VendorSet(HERE / "vendor.yaml")


def image_tag() -> str:
    """Named after the build context, so a changed Dockerfile gives a new image."""
    digest = hashlib.sha256()
    for path in sorted(CONTEXT.iterdir()):
        digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    return f"gemlift-tidl:{digest.hexdigest()[:12]}"


def unpack(vendor: VendorSet, vendor_dir: Path) -> Path:
    """Verified vendor files, unpacked once per set of hashes."""
    for file in vendor.list.files:
        state = vendor.state(file, vendor_dir)
        if state != "verified":
            raise FetchError(f"{file.name}: {state}; run 'gemlift vendor fetch' first")
    target = vendor_dir / vendor.list.backend / vendor.list.release / "unpacked"
    stamp = json.dumps(vendor.hashes, sort_keys=True)
    if (target / STAMP).is_file() and (target / STAMP).read_text(encoding="utf-8") == stamp:
        return target
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir()
    for file in vendor.list.files:
        path = vendor.path(file, vendor_dir)
        if path.suffix == ".whl":
            with zipfile.ZipFile(path) as wheel:
                wheel.extractall(target / "site")
        else:
            with tarfile.open(path) as archive:
                archive.extractall(target, filter="data")
    # Written last: an interrupted unpack is repeated.
    (target / STAMP).write_text(stamp, encoding="utf-8")
    return target


def docker_command(unpacked: Path, mounts: dict[str, tuple[Path, bool]], arguments: list[str]) -> list[str]:
    """`mounts`: container path -> (host path, writable)."""
    command = ["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}"]
    every = {"/vendor": (unpacked, False), "/worker.py": (WORKER, False), **mounts}
    for inside, (outside, writable) in every.items():
        mount = f"type=bind,source={outside.resolve()},target={inside}"
        command += ["--mount", mount if writable else f"{mount},readonly"]
    environment = {"TIDL_TOOLS_PATH": TOOLS, "LD_LIBRARY_PATH": TOOLS, "PYTHONPATH": "/vendor/site"}
    for name, value in environment.items():
        command += ["--env", f"{name}={value}"]
    return [*command, image_tag(), "python", "/worker.py", *arguments]


def ensure_image() -> None:
    if _docker(["image", "inspect", image_tag()]).returncode == 0:
        return
    # Host network: a build then works behind the same VPN or DNS setup as the PC itself.
    command = ["build", "--network", "host", "--tag", image_tag()]
    ca_file = os.environ.get("PIP_CERT") or os.environ.get("SSL_CERT_FILE")
    if ca_file and Path(ca_file).is_file():
        command += ["--secret", f"id=ca,src={ca_file}"]
    result = _docker([*command, str(CONTEXT)])
    if result.returncode != 0:
        raise ToolchainError(f"docker build failed: {_tail(result.stderr)}")


def run_worker(
    vendor_dir: Path, arguments: list[str], mounts: dict[str, tuple[Path, bool]] | None = None, log: Path | None = None
) -> dict[str, Any]:
    """Run worker.py in the container and return the JSON object on its last output line.

    The vendor libraries print a lot; `log` receives everything.
    """
    unpacked = unpack(vendor_set(), vendor_dir)
    ensure_image()
    result = _docker(docker_command(unpacked, mounts or {}, arguments)[1:])
    if log is not None:
        log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode != 0:
        raise ToolchainError(f"container command failed ({result.returncode}): {_tail(result.stderr or result.stdout)}")
    try:
        answer = json.loads(result.stdout.splitlines()[-1])
    except (IndexError, ValueError) as exc:
        raise ToolchainError(f"unexpected container output: {_tail(result.stdout)}") from exc
    if not isinstance(answer, dict):
        raise ToolchainError(f"unexpected container output: {_tail(result.stdout)}")
    return answer  # pyright: ignore[reportUnknownVariableType]


def _docker(arguments: list[str]) -> "subprocess.CompletedProcess[str]":
    try:
        return subprocess.run(["docker", *arguments], capture_output=True, text=True, errors="replace", check=False)
    except FileNotFoundError as exc:
        raise ToolchainError("docker not found; install Docker to compile models") from exc


def _tail(text: str) -> str:
    return " | ".join(text.strip().splitlines()[-3:]) or "no output"
