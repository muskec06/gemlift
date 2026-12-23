# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Write results/<board-id>/<date>-<commit>/ for one board run. Called by scripts/board-test.sh."""

import argparse
import getpass
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from gemlift.onboard.artifact import RECORD as ARTIFACT
from gemlift.onboard.artifact import ArtifactError
from gemlift.onboard.doctor import Item, board_model, diagnose, format_item, known_boards
from gemlift.onboard.launch import LOG, RunError, launch, log_lines
from gemlift.onboard.reference import stage

MAX_LINES = 20
DEPLOYED = ".gemlift/artifacts"  # in the home folder, see gemlift/deploy.py
ORDER = ("fail", "warn", "unknown")
INSTALLED = "usr/lib/gemlift-*/model"  # see gemlift/package.py
MODEL = "model "
MAX_MODELS = 6
MAX_REASON = 300
MAX_LOG_LINES = 40
"""From the start and from the end of a failed run's log, each."""
HEADLINE = ("os", "image", "kernel", "python", "sdk")


def verdict(items: "list[Item]") -> str:
    return "FAIL" if any(item.status == "fail" for item in items) else "OK"


def run_models(
    deployed: Path, sudo: bool, root: Path = Path("/"), reference: "Path | None" = None
) -> "tuple[list[Item], list[dict[str, Any]], list[dict[str, Any]]]":
    """Run `reference` and every deployed or installed model once with random input: as this user, `sudo`: also as root.

    A normal user may lack access to the accelerator, so only a failure as root is a FAIL.
    Returns the items, the records of the runs that worked, and the logs of those that did not.
    """
    folders = sorted(path.parent for path in deployed.glob(f"*/*/{ARTIFACT}") if path.parent.suffix != ".part")
    folders += sorted(path.parent for path in root.glob(f"{INSTALLED}/{ARTIFACT}"))
    items: list[Item] = []
    if not folders:
        items.append(Item("models", "", "unknown", "none deployed; see docs/board-setup.md"))
    if reference is not None:
        folders.insert(0, reference)
    records: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for folder in folders:
        for as_root in (False, True) if sudo else (False,):
            name = f"{MODEL}{folder.parent.name}/{folder.name[:6]} as {'root' if as_root else getpass.getuser()}"
            problem = "fail" if as_root else "warn"
            with tempfile.TemporaryDirectory(prefix="gemlift-") as out:
                try:
                    record = launch(folder, Path(out), sudo=as_root, root=root)
                except (ArtifactError, RunError, OSError) as exc:
                    items.append(Item(name, "did not run", problem, str(exc)[:MAX_REASON]))
                    log = log_lines(Path(out)) if (Path(out) / LOG).is_file() else []
                    if len(log) > 2 * MAX_LOG_LINES:
                        log = [*log[:MAX_LOG_LINES], "...", *log[-MAX_LOG_LINES:]]
                    failures.append({"item": name, "log": [line[:MAX_REASON] for line in log]})
                    continue
            records.append(record)
            nodes = record["node_runs"]
            used = record["ran_on"] in ("accelerator", "accelerator+cpu")
            reason = "" if used else "the accelerator was not used"
            value = f"{record['ran_on']} (node runs: {nodes['accelerator']} accelerator, {nodes['cpu']} cpu)"
            items.append(Item(name, value, "ok" if used else problem, reason))
    return items, records, failures


def summary_lines(title: str, items: "list[Item]") -> "list[str]":
    """At most MAX_LINES lines; problems first, the last line is the verdict."""
    values = {item.name: item.value for item in items}
    head = [title, " | ".join(f"{name} {values.get(name) or '?'}" for name in HEADLINE)]
    problems = [format_item(item) for status in ORDER for item in items if item.status == status]
    ran = [item for item in items if item.status == "ok" and item.name.startswith(MODEL)]
    passed = [item.name for item in items if item.status == "ok" and item not in ran]
    head += [format_item(item) for item in ran[:MAX_MODELS]]
    if len(ran) > MAX_MODELS:
        head.append(f"... {len(ran) - MAX_MODELS} more models in summary.json")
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
    parser.add_argument("--sudo", action="store_true", help="run the deployed models as root too")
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
        print(f"board not recognised: '{model}'. Name it with --board: {', '.join(known_boards())}\nboard-test: FAIL")
        return 1

    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        Path(work).chmod(0o755)
        models, runs, failures = run_models(Path.home() / DEPLOYED, args.sudo, reference=stage(board_id, Path(work)))
    items += models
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
        "items": [item._asdict() for item in items],
        "runs": runs,
        "failures": failures,
    }
    (folder / "summary.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text = "\n".join(summary_lines(f"{board_id} {now:%Y-%m-%d %H:%M} commit {commit}", items)) + "\n"
    (folder / "summary.txt").write_text(text, encoding="utf-8")
    args.folder_file.write_text(str(folder), encoding="utf-8")
    print(text, end="")
    return 0 if verdict(items) == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
