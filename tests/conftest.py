# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import os
from pathlib import Path

import pytest

PACKAGES = {
    "t3-gem-o1-edgeai": "11.0-3~ubuntu22.04",
    "t3-edgeai-firmware": "11.0.1",
    "arm-tidl-j722s": "11.0.0-2~ubuntu22.04",
    "t3-onnxruntime": "1.15.0-3~ubuntu22.04",
}


def write(root: Path, name: str, text: str = "") -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def board(tmp_path: Path) -> Path:
    """A file tree that looks like a prepared O1. It imitates documented values, it is not a board run."""
    root = tmp_path / "board"
    write(root, "proc/device-tree/model", "T3 Gemstone O1 Obsidian\x00")
    write(root, "etc/os-release", 'NAME="Ubuntu"\nPRETTY_NAME="Ubuntu 22.04.5 LTS"\nIMAGE_VERSION=test\n')
    write(root, "proc/sys/kernel/osrelease", "6.12.24-ti\n")
    write(root, "proc/meminfo", "MemTotal:        2577408 kB\nMemFree: 1 kB\n")
    blocks = [f"Package: {n}\nStatus: install ok installed\nVersion: {v}\n" for n, v in PACKAGES.items()]
    blocks.append("Package: gone\nStatus: deinstall ok config-files\nVersion: 1\nDescription: x\n more: text\n")
    write(root, "var/lib/dpkg/status", "\n".join(blocks))
    write(root, "opt/t3-edgeai-env")
    write(root, "usr/lib/libvx_tidl_rt.so")
    write(root, "usr/lib/libvx_tidl_rt.so.1.0")
    write(root, "usr/lib/libtidl_onnxrt_EP.so")
    for index, name in enumerate(("j722s-c71_0-fw", "j722s-c71_1-fw")):
        write(root, f"sys/class/remoteproc/remoteproc{index}/firmware", f"{name}\n")
        write(root, f"sys/class/remoteproc/remoteproc{index}/state", "running\n")
    write(root, "dev/mem")
    return root


# Runs the command here, in a home folder of its own, after a login message.
SSH = """#!/bin/sh
echo call >> "$SSH_CALLS"
for last; do :; done
echo Welcome
HOME="$BOARD_HOME" exec sh -c "$last"
"""


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "ssh").write_text(SSH)
    (tools / "ssh").chmod(0o755)
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("BOARD_HOME", str(folder))
    monkeypatch.setenv("SSH_CALLS", str(tmp_path / "calls"))
    return folder
