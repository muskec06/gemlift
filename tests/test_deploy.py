# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import os
from pathlib import Path

import pytest

from gemlift.deploy import DeployError, Remote, code_archive, deploy
from gemlift.onboard.artifact import write_record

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


def artifact(folder: Path, board: str = "t3-gem-o1", sdk: str = "11.0") -> Path:
    (folder / "tidl").mkdir(parents=True)
    (folder / "model.onnx").write_bytes(b"model")
    (folder / "tidl" / "net.bin").write_bytes(b"net")
    write_record(folder, {"name": "small", "key": "abc", "board": board, "sdk": sdk})
    return folder


REMOTE = Remote("board", "gemstone")


def test_deploy_once_and_repair(tmp_path: Path, board: Path, home: Path) -> None:
    source = artifact(tmp_path / "artifact")
    assert deploy(source, REMOTE, str(board))
    target = home / ".gemlift/artifacts/small/abc"
    assert (target / "tidl/net.bin").read_bytes() == b"net"
    assert [path.name for path in target.parent.iterdir()] == ["abc"]
    assert not deploy(source, REMOTE, str(board))
    assert (tmp_path / "calls").read_text().count("call") == 3  # check and upload, then only a check

    (target / "model.onnx").write_bytes(b"damaged")
    assert deploy(source, REMOTE, str(board))
    assert (target / "model.onnx").read_bytes() == b"model"


@pytest.mark.parametrize(
    ("made_for", "message"),
    [({"sdk": "11.1"}, "SDK 11.1, the board has 11.0-3"), ({"board": "other"}, "made for other, this machine is t3-")],
)
def test_refused_before_upload(tmp_path: Path, board: Path, home: Path, made_for: dict[str, str], message: str) -> None:
    with pytest.raises(DeployError, match=message):
        deploy(artifact(tmp_path / "artifact", **made_for), REMOTE, str(board))
    assert not (home / ".gemlift/artifacts").exists()


def test_a_pc_is_not_a_board(tmp_path: Path, home: Path) -> None:
    with pytest.raises(DeployError, match="not a known board"):
        deploy(artifact(tmp_path / "artifact"), REMOTE, str(tmp_path / "empty"))


def test_unreachable_board(tmp_path: Path, home: Path) -> None:
    (tmp_path / "bin" / "ssh").write_text("#!/bin/sh\necho 'No route to host' >&2\nexit 255\n")
    with pytest.raises(DeployError, match=r"gemstone@board: exit code 255: No route to host"):
        deploy(artifact(tmp_path / "artifact"), REMOTE)


@pytest.mark.parametrize("host", ["-oProxyCommand=x", "", "a b", "root@board"])
def test_host_cannot_be_an_option(host: str) -> None:
    with pytest.raises(DeployError, match="not a host or user name"):
        Remote(host, "gemstone")


def test_code_archive_is_repeatable() -> None:
    assert code_archive() == code_archive()
    assert b"gemlift/_boards/t3-gem-o1/profile.yaml" in code_archive()
