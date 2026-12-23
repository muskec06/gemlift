# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from gemlift.onboard.board_test import MAX_LINES, summary_lines
from gemlift.onboard.doctor import Doctor, Item, detect_board, diagnose
from gemlift.onboard.profile import boards_dir, read_profile

ROOT = Path(__file__).resolve().parent.parent
PROFILE = boards_dir() / "t3-gem-o1" / "profile.yaml"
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


def run(root: Path, access: bool = True, python: str = "3.10.12") -> dict[str, Item]:
    items = Doctor(read_profile(PROFILE), root, python=python, can_access=lambda _: access).run()
    return {item.name: item for item in items}


def as_strings(node: object) -> object:
    if isinstance(node, dict):
        return {key: as_strings(value) for key, value in node.items()}
    return [as_strings(value) for value in node] if isinstance(node, list) else str(node)


def test_board_reader_agrees_with_yaml() -> None:
    for path in boards_dir().glob("*/profile.yaml"):
        assert read_profile(path) == as_strings(yaml.safe_load(path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("text", ["a: [1]\n", "a: b # c\n", "a:\n", "a: 'b'\n", "a:\n  b: c\n d: e\n", "a: |\n  b\n"])
def test_board_reader_refuses_what_it_cannot_read(tmp_path: Path, text: str) -> None:
    path = tmp_path / "profile.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=r"profile\.yaml:\d+: "):
        read_profile(path)


def test_prepared_board_is_all_ok(board: Path) -> None:
    items = run(board)
    assert {name: item for name, item in items.items() if item.status != "ok"} == {}
    assert items["sdk"].value == "11.0-3~ubuntu22.04"
    assert items["libvx_tidl_rt.so"].value == "/usr/lib/libvx_tidl_rt.so.1.0"
    assert detect_board(board) == "t3-gem-o1"


def test_version_mismatch_is_a_warning(board: Path) -> None:
    write(board, "etc/os-release", 'PRETTY_NAME="Ubuntu 24.04 LTS"\n')
    status = board / "var/lib/dpkg/status"
    status.write_text(status.read_text().replace("Version: 11.0-3", "Version: 11.01-1"))
    items = run(board, python="3.100.0")
    assert [items[name].status for name in ("os", "sdk", "python", "image")] == ["warn", "warn", "warn", "unknown"]
    assert items["python"].reason == "profile expects 3.10"


def test_missing_parts_fail_on_a_board(board: Path) -> None:
    (board / "var/lib/dpkg/status").unlink()
    (board / "opt/t3-edgeai-env").unlink()
    write(board, "sys/class/remoteproc/remoteproc0/state", "offline\n")
    (board / "sys/class/remoteproc/remoteproc1/firmware").unlink()
    items = run(board, access=False)
    for name in ("sdk", "arm-tidl-j722s", "env_file", "j722s-c71_0-fw", "j722s-c71_1-fw"):
        assert items[name].status == "fail", name
    assert items["access /dev/mem"].status == "warn"


def test_unreadable_files_are_unknown(board: Path) -> None:
    # A directory in place of a file fails to read for every user, root included.
    for name in ("etc/os-release", "proc/meminfo", "var/lib/dpkg/status"):
        (board / name).unlink()
        (board / name).mkdir()
    items = run(board)
    for name in ("os", "ram", "sdk", "packages"):
        assert items[name].status == "unknown", name
        assert items[name].reason.startswith("cannot check"), name
    assert items["kernel"].status == "ok"


def test_empty_root_is_unknown_not_failed(tmp_path: Path) -> None:
    items = run(tmp_path)
    assert {item.status for name, item in items.items() if name not in ("python", "disk")} == {"unknown"}
    assert detect_board(tmp_path) is None


def test_unknown_board_id() -> None:
    with pytest.raises(ValueError, match="unknown board 'nope'"):
        diagnose("nope")


def test_doctor_runs_without_third_party_packages() -> None:
    command = [sys.executable, "-S", "-m", "gemlift.onboard.doctor", "--json"]  # -S: no site-packages
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert json.loads(result.stdout)["board"] == "t3-gem-o1", result.stderr


@pytest.mark.parametrize("problems", [0, 14, 60])
def test_summary_length(problems: int) -> None:
    items = [Item(f"p{i}", "", "warn", "x") for i in range(problems)] + [Item("os", "Ubuntu", "ok", "")]
    lines = summary_lines("title", items)
    assert len(lines) <= MAX_LINES
    assert lines[-1] == "board-test: OK"
    if problems > MAX_LINES:
        shown = sum(line.startswith("warn") for line in lines)
        assert f"... {problems - shown} more in summary.json" in lines


def test_summary_fails_and_lists_failures_first() -> None:
    lines = summary_lines("title", [Item("a", "", "warn", ""), Item("b", "", "fail", "")])
    assert lines[2].startswith("fail")
    assert lines[-1] == "board-test: FAIL"


# --- scripts/board-test.sh against a local remote; `python3` is wrapped to see the fake board ---

WRAPPER = """#!/bin/sh
exec "{python}" -S -c '
import functools, sys
from pathlib import Path
from gemlift.onboard import board_test as b
root = Path("{root}")
b.board_model = functools.partial(b.board_model, root)
b.diagnose = functools.partial(b.diagnose, root=root)
sys.exit(b.main(sys.argv[3:]))
' "$@"
"""


class Clone:
    def __init__(self, tmp_path: Path, board: Path) -> None:
        self.home = tmp_path
        self.path = tmp_path / "clone"
        wrapper = tmp_path / "bin" / "python3"
        wrapper.parent.mkdir()
        wrapper.write_text(WRAPPER.format(python=sys.executable, root=board))
        wrapper.chmod(0o755)
        identity = {f"GIT_{who}_{k}": "t" for who in ("AUTHOR", "COMMITTER") for k in ("NAME", "EMAIL")}
        path = f"{wrapper.parent}:{os.environ['PATH']}"
        clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env = {**clean, **identity, "PATH": path, "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1"}
        self.git("init", "-q", "--bare", "-b", "main", "remote.git", cwd=tmp_path)
        self.git("clone", "-q", "remote.git", "clone", cwd=tmp_path)
        for name in ("gemlift", "boards", "pyproject.toml", "scripts/board-test.sh"):
            (self.path / name).parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", "-r", str(ROOT / name), str(self.path / name)], check=True)
        self.git("checkout", "-q", "-B", "main")
        self.git("add", ".")
        self.git("commit", "-qm", "code")
        self.git("push", "-q", "-u", "origin", "main")

    def git(self, *args: str, cwd: Path | None = None) -> str:
        done = subprocess.run(
            ["git", *args], cwd=cwd or self.path, env=self.env, capture_output=True, text=True, check=True
        )
        return done.stdout.strip()

    def board_test(self, *args: str) -> tuple[int, list[str]]:
        command = ["bash", "scripts/board-test.sh", *args]
        done = subprocess.run(command, cwd=self.path, env=self.env, capture_output=True, text=True, check=False)
        return done.returncode, done.stdout.splitlines()


@pytest.fixture
def clone(tmp_path: Path, board: Path) -> Clone:
    return Clone(tmp_path, board)


def test_script_pushes_only_results(clone: Clone) -> None:
    (clone.path / "note.txt").write_text("stays local")
    clone.git("add", "note.txt")
    code, lines = clone.board_test("--push")
    assert (code, lines[-2:]) == (0, ["push: OK", "board-test: OK"])
    pushed = clone.git("show", "--name-only", "--format=", "origin/main").splitlines()
    assert [Path(name).name for name in pushed] == ["summary.json", "summary.txt"]
    first = json.loads((clone.path / pushed[0]).read_text())
    assert first["modified"] is True  # note.txt is staged
    # A result commit does not change the code id, so a second run writes to the same folder.
    assert clone.board_test()[1][-1] == f"written: {Path(pushed[0]).parent}"


def test_script_takes_in_a_moved_main(clone: Clone) -> None:
    clone.git("clone", "-q", "remote.git", "other", cwd=clone.home)
    clone.git("commit", "-q", "--allow-empty", "-m", "moved", cwd=clone.home / "other")
    clone.git("push", "-q", cwd=clone.home / "other")
    code, lines = clone.board_test("--push")
    assert (code, lines[-2:]) == (0, ["push: OK", "board-test: OK"])
    assert "moved" in clone.git("log", "--format=%s", "origin/main")


def test_script_keeps_the_result_when_push_fails(clone: Clone) -> None:
    (clone.home / "remote.git").rename(clone.home / "away.git")
    code, lines = clone.board_test("--push")
    assert code == 1
    assert any(line.startswith("push: FAIL") for line in lines)
    assert any("git push origin HEAD" in line for line in lines)
    assert list(clone.path.glob("results/t3-gem-o1/*/summary.txt"))


def test_script_reports_a_failing_board_but_still_pushes(clone: Clone, board: Path) -> None:
    write(board, "sys/class/remoteproc/remoteproc0/state", "crashed\n")
    code, lines = clone.board_test("--push")
    assert (code, lines[-2:]) == (1, ["push: OK", "board-test: FAIL"])


def test_script_records_nothing_on_a_pc(clone: Clone, board: Path) -> None:
    (board / "proc/device-tree/model").unlink()
    code, lines = clone.board_test("--push")
    assert (code, lines[-1]) == (1, "board-test: FAIL")
    assert not (clone.path / "results").exists()


def test_script_needs_a_name_for_an_unknown_board(clone: Clone, board: Path) -> None:
    write(board, "proc/device-tree/model", "Some Other Name\x00")
    code, lines = clone.board_test()
    assert code == 1
    assert "Name it with: --board t3-gem-o1" in lines[0]
    code, lines = clone.board_test("--board", "t3-gem-o1")
    assert code == 0
    assert any("profile expects Gemstone O1" in line for line in lines)
