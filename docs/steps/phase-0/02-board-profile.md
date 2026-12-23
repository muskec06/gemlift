# 02 — Board profile

**Goal:** One typed description of a board that the rest of the code uses.

**To do**
- `gemlift/board/`: pydantic model for `boards/<id>/profile.yaml` (id, name, soc, cpu, accelerator backend and device, ram, reference_env: os, python, edgeai_sdk, optional ssh defaults: user, host name hint).
- Loader with clear errors (file, field, reason); profiles found from the repo `boards/` folder and from the installed package.
- Finish `boards/t3-gem-o1/profile.yaml` from docs/ecosystem.md; keep "confirm" marks for values only the board can prove.
- CLI: `gemlift board list`, `gemlift board show <id>` (short text; `--json`).
- Tests: valid profile, missing field, unknown backend, list output.

**Done when:** check clean; `uv run gemlift board show t3-gem-o1` prints the profile; pushed.

**Out of scope:** SSH, any backend code, a second board.
