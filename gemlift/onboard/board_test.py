# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Write results/<board-id>/<date>-<commit>/ for one board run. Called by scripts/board-test.sh."""

import argparse
import getpass
import json
import sys
from datetime import datetime
from pathlib import Path

from gemlift.onboard.doctor import Item, board_model, diagnose, format_item

MAX_LINES = 20
ORDER = ("fail", "warn", "unknown")
HEADLINE = ("os", "image", "kernel", "python", "sdk")


def verdict(items: "list[Item]") -> str:
    return "FAIL" if any(item.status == "fail" for item in items) else "OK"


def summary_lines(title: str, items: "list[Item]") -> "list[str]":
    """At most MAX_LINES lines; problems first, the last line is the verdict."""
    values = {item.name: item.value for item in items}
    head = [title, " | ".join(f"{name} {values.get(name) or '?'}" for name in HEADLINE)]
    problems = [format_item(item) for status in ORDER for item in items if item.status == status]
    passed = [item.name for item in items if item.status == "ok"]
    room = MAX_LINES - len(head) - 2
    if len(problems) > room:
        hidden = len(problems) - room + 1
        problems = [*problems[: room - 1], f"... {hidden} more in summary.json"]
    return [*head, *problems, f"ok ({len(passed)}): {', '.join(passed)}", f"board-test: {verdict(items)}"]


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="board-test")
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--modified", action="store_true", help="the checkout has local changes")
    parser.add_argument("--board", help="board id, when the device tree is not recognised")
    parser.add_argument("--folder-file", type=Path, required=True, help="the result folder's path is written here")
    args = parser.parse_args(argv)

    model = board_model()
    if not model:
        print("not a board (no device tree model): nothing recorded\nboard-test: FAIL")
        return 1
    try:
        board_id, detected, items = diagnose(args.board)
    except ValueError as exc:
        print(f"{exc}\nboard-test: FAIL")
        return 1
    if not detected and not args.board:
        print(f"board not recognised: '{model}'. Name it with: --board {board_id}\nboard-test: FAIL")
        return 1

    now = datetime.now().astimezone()
    folder: Path = args.results / board_id / f"{now:%Y-%m-%d}-{args.commit}"
    folder.mkdir(parents=True, exist_ok=True)
    commit = args.commit + (" (modified)" if args.modified else "")
    record = {
        "board": board_id,
        "detected": detected,
        "time": now.isoformat(timespec="seconds"),
        "commit": args.commit,
        "modified": args.modified,
        "user": getpass.getuser(),
        "result": verdict(items),
        "doctor": [item._asdict() for item in items],
    }
    (folder / "summary.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text = "\n".join(summary_lines(f"{board_id} {now:%Y-%m-%d %H:%M} commit {commit}", items)) + "\n"
    (folder / "summary.txt").write_text(text, encoding="utf-8")
    args.folder_file.write_text(str(folder), encoding="utf-8")
    print(text, end="")
    return 0 if verdict(items) == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
