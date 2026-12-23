# Phase 5 — older handoff notes

### phase-5/01-guides, 02-upstream-proposals, phase-6/01-interface-review — done (this commit)
- What exists: docs/en, docs/tr, tests/test_guides.py, docs/upstream.md (nothing sent), docs/second-board.md; `compile` refuses an SDK the vendor release is not for (`sdk` in vendor.yaml).
- Next step will use: results/ of the first board run.
- Run: `uv run pytest -q tests/test_guides.py`
- Board: docs/board-setup.md, then `git pull && bash scripts/board-test.sh --push --sudo`; expect `push: OK` and `board-test: OK`.
- Decision: D-044 to D-046. `compile` warns under 0.95 correlation; a stopped gemlift now stops its container.
- Open/problem: owner decisions open: upstream proposals, second board, camera version of the application.
