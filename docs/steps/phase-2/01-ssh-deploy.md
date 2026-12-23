# 01 — Deploy over SSH

**Goal:** `gemlift deploy <artifact folder> --host <board>` puts a compiled model on the board, checked, with nothing to install there first.

**To do**
- The PC's own `ssh`; host key checks stay on. gemlift stores no password or key.
- Everything goes under `~/.gemlift` on the board: gemlift's on-board code in `lib/<hash>/`, models in `artifacts/<name>/<key>/`.
- The board refuses a model made for another board or SDK, before the upload; files are verified after the upload and appear under their final name only when complete.
- Deploying the same model again sends nothing.
- Fast tests with a stand-in `ssh` and a fixture board tree; try once against a real SSH server on a PC.

**Done when:** check clean; pushed. Board use is recorded in the gate.

**Out of scope:** running the model, removing old models from the board.
