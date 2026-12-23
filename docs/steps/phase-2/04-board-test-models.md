# 04 — Board test runs the deployed models; root or not

**Goal:** one `scripts/board-test.sh` run answers the open questions of phases 0, 1 and 2.

**To do**
- board-test runs every model found under `~/.gemlift/artifacts` with random input and records where it ran.
- It runs as the normal user first; with `--sudo` again as root, so that the record shows whether root is needed.
- docs/board-setup.md: how to deploy a model before the test.

**Done when:** check clean; pushed; STATUS has the owner's commands.

**Out of scope:** changing permissions on the board. If root is needed, the reason is documented at the gate.
