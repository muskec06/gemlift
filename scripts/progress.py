#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Short progress summary for reports. Standard library only."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    status = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8")
    states = re.findall(r"^\| \[?[\w./-]+.*\| (done|partial|awaiting board|pending) \|\s*$", status, flags=re.M)
    counts = {s: states.count(s) for s in ("done", "partial", "awaiting board", "pending")}
    print(f"steps (current phase): {counts}")
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    decision_count = len(re.findall(r"^\| D-\d+", decisions, flags=re.M))
    print(f"decisions: {decision_count}")
    runs = sorted(p for p in (ROOT / "results").glob("*/*") if p.is_dir())
    print(f"board runs: {len(runs)}" + (f" (last: {runs[-1].relative_to(ROOT)})" if runs else ""))
    log = subprocess.run(["git", "log", "--oneline", "-5"], cwd=ROOT, capture_output=True, text=True, check=False)
    print("last commits:\n" + log.stdout.rstrip())


if __name__ == "__main__":
    main()
