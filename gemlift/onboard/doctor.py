# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Report what this board has: system, Edge AI packages, accelerator state.

Runs without installation: python3 -m gemlift.onboard.doctor
Reads files only, changes nothing and never stops on a missing one.
"""

import argparse
import json
import os
import platform
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from gemlift.onboard.profile import PROFILE_NAME, Node, boards_dir, list_at, read_profile, text_at

LIBRARY_DIRS = ("usr/lib", "usr/lib/aarch64-linux-gnu", "usr/local/lib", "opt")
MIN_FREE_GB = 2.0
IMAGE_KEYS = ("IMAGE_VERSION", "BUILD_ID")


class Item(NamedTuple):
    name: str
    value: str
    status: str
    """ok | warn | fail | unknown"""
    reason: str


class Doctor:
    """All checks against `root` (a fixture tree in tests, / on the board)."""

    def __init__(
        self,
        profile: "dict[str, Node]",
        root: Path = Path("/"),
        python: str = platform.python_version(),
        can_access: "Callable[[Path], bool]" = lambda path: os.access(path, os.R_OK | os.W_OK),
    ) -> None:
        self.profile = profile
        self.root = root
        self.python = python
        self.can_access = can_access
        self.on_board = bool(board_model(root))
        # Without a device tree this is a PC: absence proves nothing about the board.
        self.missing = "fail" if self.on_board else "unknown"

    def run(self) -> "list[Item]":
        checks: list[tuple[str, Callable[[], list[Item]]]] = [
            ("board", self._board),
            ("os", self._os),
            ("image", self._image),
            ("kernel", self._kernel),
            ("python", self._python),
            ("ram", self._ram),
            ("disk", self._disk),
            ("sdk", self._sdk),
            ("packages", self._packages),
            ("env_file", self._env_file),
            ("libraries", self._libraries),
            ("firmware", self._firmware),
            ("access", self._access),
        ]
        items: list[Item] = []
        for name, check in checks:
            try:
                items += check()
            except Exception as exc:  # one broken probe must not hide the others
                items.append(Item(name, "", "unknown", f"cannot check: {exc}"))
        return items

    def _expected(self, key: str) -> str:
        return text_at(self.profile, "reference_env", key)

    def _compare(self, name: str, value: str, expected: str, matches: bool) -> "list[Item]":
        if matches:
            return [Item(name, value, "ok", "")]
        return [Item(name, value, "warn", f"profile expects {expected}")]

    def _board(self) -> "list[Item]":
        model = board_model(self.root)
        if not model:
            return [Item("board", "", "unknown", "no device tree model; not a board?")]
        expected = text_at(self.profile, "checks", "model_contains")
        return self._compare("board", model, expected, expected in model)

    def _os(self) -> "list[Item]":
        name = self._os_release().get("PRETTY_NAME", "")
        if not name:
            return [Item("os", "", "unknown", "no PRETTY_NAME in /etc/os-release")]
        expected = self._expected("os")
        return self._compare("os", name, expected, has_prefix(name, expected))

    def _image(self) -> "list[Item]":
        release = self._os_release()
        for key in IMAGE_KEYS:
            if release.get(key):
                return [Item("image", release[key], "ok", "")]
        name = text_at(self.profile, "checks", "image_file")
        path = self._path(name)
        text = path.read_text(encoding="utf-8", errors="replace").strip() if name and path.is_file() else ""
        if text and text != release.get("PRETTY_NAME"):  # plain Ubuntu writes its own name there
            return [Item("image", text.splitlines()[0], "ok", "")]
        return [Item("image", "", "unknown", "image version not recorded")]

    def _kernel(self) -> "list[Item]":
        return [Item("kernel", self._read("proc/sys/kernel/osrelease").strip(), "ok", "")]

    def _python(self) -> "list[Item]":
        expected = self._expected("python")
        return self._compare("python", self.python, expected, has_prefix(self.python, expected))

    def _ram(self) -> "list[Item]":
        for line in self._read("proc/meminfo").splitlines():
            if line.startswith("MemTotal:"):
                usable = int(line.split()[1]) // 1024
                fitted = text_at(self.profile, "ram_gb")
                return [Item("ram", f"{usable} MiB", "ok", f"usable by Linux, {fitted} GB fitted")]
        return [Item("ram", "", "unknown", "no MemTotal in /proc/meminfo")]

    def _disk(self) -> "list[Item]":
        free = shutil.disk_usage(self.root).free / 1e9
        if free < MIN_FREE_GB:
            return [Item("disk", f"{free:.1f} GB free", "warn", f"less than {MIN_FREE_GB:g} GB free")]
        return [Item("disk", f"{free:.1f} GB free", "ok", "")]

    def _sdk(self) -> "list[Item]":
        package = text_at(self.profile, "checks", "sdk_package")
        version = self._installed().get(package, "")
        if not version:
            return [Item("sdk", "", self.missing, f"package {package} not installed")]
        expected = self._expected("edgeai_sdk")
        return self._compare("sdk", version, expected, has_prefix(version, expected))

    def _packages(self) -> "list[Item]":
        installed = self._installed()
        return [
            Item(name, installed[name], "ok", "")
            if name in installed
            else Item(name, "", self.missing, "package not installed")
            for name in list_at(self.profile, "checks", "packages")
        ]

    def _env_file(self) -> "list[Item]":
        name = text_at(self.profile, "checks", "env_file")
        if self._path(name).is_file():
            return [Item("env_file", name, "ok", "")]
        return [Item("env_file", "", self.missing, f"{name} not found")]

    def _libraries(self) -> "list[Item]":
        items: list[Item] = []
        for name in list_at(self.profile, "checks", "libraries"):
            found = sorted(p for folder in LIBRARY_DIRS for p in (self.root / folder).glob(f"{name}*"))
            if found:
                # The longest name carries the version: libx.so -> libx.so.1.0
                best = max(found, key=lambda p: (len(p.name), str(p)))
                items.append(Item(name, "/" + str(best.relative_to(self.root)), "ok", ""))
            else:
                where = ", ".join("/" + folder for folder in LIBRARY_DIRS)
                status = "warn" if self.on_board else "unknown"
                items.append(Item(name, "", status, f"not found in {where}"))
        return items

    def _firmware(self) -> "list[Item]":
        states: dict[str, str] = {}
        for core in sorted((self.root / "sys/class/remoteproc").glob("*")):
            try:
                states[(core / "firmware").read_text().strip()] = (core / "state").read_text().strip()
            except OSError:
                continue  # reported below as "no remote core uses it"
        items: list[Item] = []
        for name in list_at(self.profile, "checks", "firmware"):
            state = states.get(name, "")
            if not state:
                items.append(Item(name, "", self.missing, "no remote core uses it; overlay enabled in /boot/uEnv.txt?"))
            elif state in ("running", "attached"):
                items.append(Item(name, state, "ok", ""))
            else:
                items.append(Item(name, state, "fail", "accelerator core is not running"))
        return items

    def _access(self) -> "list[Item]":
        items: list[Item] = []
        for name in list_at(self.profile, "checks", "access_paths"):
            path = self._path(name)
            if not path.exists():
                items.append(Item(f"access {name}", "", self.missing, "not found"))
            elif self.can_access(path):
                items.append(Item(f"access {name}", "yes", "ok", ""))
            else:
                items.append(Item(f"access {name}", "no", "warn", "this user cannot reach the accelerator; root can"))
        return items

    def _path(self, absolute: str) -> Path:
        return self.root / absolute.lstrip("/")

    def _read(self, relative: str) -> str:
        return (self.root / relative).read_text(encoding="utf-8", errors="replace")

    def _os_release(self) -> "dict[str, str]":
        pairs = (line.split("=", 1) for line in self._read("etc/os-release").splitlines() if "=" in line)
        return {key.strip(): value.strip().strip('"') for key, value in pairs}

    def _installed(self) -> "dict[str, str]":
        """Package name -> version, from the dpkg database."""
        status = self.root / "var/lib/dpkg/status"
        if not status.exists():
            return {}
        result: dict[str, str] = {}
        for block in self._read("var/lib/dpkg/status").split("\n\n"):
            fields = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line and line[0] != " ")
            if fields.get("Status", "").endswith(" installed"):
                result[fields.get("Package", "")] = fields.get("Version", "")
        return result


def has_prefix(value: str, prefix: str) -> bool:
    """True for 3.10.12 with 3.10, false for 3.100 with 3.10."""
    return value.startswith(prefix) and not value[len(prefix) : len(prefix) + 1].isdigit()


def board_model(root: Path = Path("/")) -> str:
    """Board name from the device tree; empty on a PC."""
    try:
        text = (root / "proc/device-tree/model").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return text.replace("\x00", "").strip()


def detect_board(root: Path = Path("/"), boards: "Path | None" = None) -> "str | None":
    """Id of the profile that matches the device tree, if any."""
    model = board_model(root)
    if not model:
        return None
    for path in sorted((boards or boards_dir()).glob(f"*/{PROFILE_NAME}")):
        marker = text_at(read_profile(path), "checks", "model_contains")
        if marker and marker in model:
            return path.parent.name
    return None


def known_boards() -> "list[str]":
    return sorted(path.parent.name for path in boards_dir().glob(f"*/{PROFILE_NAME}"))


def default_board() -> str:
    """The profile with "default: true"."""
    boards = known_boards()
    marked = [name for name in boards if text_at(read_profile(boards_dir() / name / PROFILE_NAME), "default") == "true"]
    return (marked or boards)[0]


def diagnose(board: "str | None" = None, root: Path = Path("/")) -> "tuple[str, bool, list[Item]]":
    """(board id, whether it was detected, items). Falls back to the default board."""
    detected = detect_board(root)
    board_id = board or detected or default_board()
    if board_id not in known_boards():
        raise ValueError(f"unknown board '{board_id}' (known: {', '.join(known_boards())})")
    profile = read_profile(boards_dir() / board_id / PROFILE_NAME)
    return board_id, board_id == detected, Doctor(profile, root).run()


def format_item(item: Item) -> str:
    reason = f"  ({item.reason})" if item.reason else ""
    return f"{item.status:<8}{item.name}: {item.value or '-'}{reason}"


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="doctor", description="Report what this board has. Changes nothing.")
    parser.add_argument("--board", help="board id; default: detected from the device tree")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    try:
        board_id, detected, items = diagnose(args.board)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"board": board_id, "detected": detected, "items": [i._asdict() for i in items]}, indent=2))
    else:
        print(f"board profile: {board_id} ({'detected' if detected else 'not detected, assumed'})")
        print("\n".join(format_item(item) for item in items))
    return 1 if any(item.status == "fail" for item in items) else 0


if __name__ == "__main__":
    sys.exit(main())
