# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Board side of `gemlift deploy`. The last line printed is a JSON object for the PC."""

import argparse
import json
import shutil
import sys
from pathlib import Path

from gemlift.onboard.artifact import ArtifactError, read_record
from gemlift.onboard.doctor import detect_board, diagnose, has_prefix


def refusal(board: str, sdk: str, root: Path) -> str:
    """Why a model made for this board and SDK cannot run here; empty if it can."""
    detected = detect_board(root)
    if detected != board:
        return f"the model was made for {board}, this machine is {detected or 'not a known board'}"
    installed = next((item.value for item in diagnose(board, root)[2] if item.name == "sdk"), "")
    if not installed:
        return "the Edge AI package is not installed; see docs/board-setup.md"
    if not has_prefix(installed, sdk):
        return f"the model was made for SDK {sdk}, the board has {installed}; compile it for that version"
    return ""


def is_complete(folder: Path) -> bool:
    try:
        read_record(folder)
    except ArtifactError:
        return False
    return True


def accept(part: Path, final: Path, board: str, sdk: str) -> None:
    """Verify the uploaded folder, then give it its final name. Replaces a damaged older copy."""
    read_record(part, board, sdk)
    if final.exists():
        shutil.rmtree(final)
    part.rename(final)


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="receive")
    parser.add_argument("command", choices=("check", "accept"))
    parser.add_argument("folder", type=Path, help="final folder of the model")
    parser.add_argument("--board", required=True)
    parser.add_argument("--sdk", required=True)
    parser.add_argument("--root", type=Path, default=Path("/"), help="another file system root, for tests")
    args = parser.parse_args(argv)
    if args.command == "check":
        answer = {"refused": refusal(args.board, args.sdk, args.root), "present": is_complete(args.folder)}
    else:
        try:
            accept(args.folder.with_name(f"{args.folder.name}.part"), args.folder, args.board, args.sdk)
            answer = {"refused": "", "present": True}
        except ArtifactError as exc:
            answer = {"refused": f"upload damaged: {exc}", "present": False}
    print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main())
