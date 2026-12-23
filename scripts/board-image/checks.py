# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Called by inside.sh. Everything must be as on a board, up to the hardware that is missing here."""

import json
import sys
import tempfile
from pathlib import Path

from gemlift.onboard.artifact import RECORD, write_record
from gemlift.onboard.doctor import detect_board
from gemlift.onboard.launch import launch
from gemlift.onboard.reference import stage

# The container has no accelerator cores, no /dev/mem and no version of T3's image.
NO_HARDWARE = {"j722s-c71_0-fw", "j722s-c71_1-fw", "access /dev/mem", "image", "models"}


def run_on_cpu(work: Path) -> str:
    """The reference model without its compiled parts, in the board's own ONNX Runtime."""
    board = detect_board()
    folder = stage(board, work) if board else None
    if folder is None:
        raise RuntimeError("the board's packages have no reference model")
    record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
    (folder / RECORD).unlink()
    for path in (folder / "tidl").iterdir():
        path.unlink()
    record["result"]["subgraphs"] = 0
    write_record(folder, {key: value for key, value in record.items() if key not in ("files", "format")})
    out = work / "out"
    out.mkdir()
    answer = launch(folder, out, repeat=1, warmup=0)
    return f"{answer['ran_on']}, {answer['node_runs']['cpu']} nodes, {len(answer['outputs'])} outputs"


def main() -> int:
    log, results = Path(sys.argv[1]), Path(sys.argv[2])
    problems: list[str] = []
    if "push: OK" not in log.read_text(encoding="utf-8", errors="replace"):
        problems.append("the result was not pushed")
    records = sorted(results.glob("*/*/summary.json"))
    if len(records) != 1:
        problems.append(f"{len(records)} results written")
    for path in records:
        for item in json.loads(path.read_text(encoding="utf-8"))["items"]:
            stopped_at_hardware = item["name"].startswith("model ") and "/dev/mem" in item["reason"]
            if item["status"] != "ok" and item["name"] not in NO_HARDWARE and not stopped_at_hardware:
                problems.append(f"{item['name']}: {item['value'] or '-'} ({item['reason']})")
    with tempfile.TemporaryDirectory() as work:
        ran = run_on_cpu(Path(work))
    print(f"reference model without accelerator: {ran}")
    if not ran.startswith("cpu, "):
        problems.append("the reference model should have run on the cpu")
    print("\n".join([*(f"problem: {problem}" for problem in problems), f"checks: {'FAIL' if problems else 'OK'}"]))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
