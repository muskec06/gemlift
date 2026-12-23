# Contributing

- Work happens on `main` in small steps; see docs/STATUS.md for the next one.
- Before pushing: `bash scripts/setup.sh && bash scripts/check.sh` must end with `check: OK`.
- Commit from your own GitHub account so your work carries your name.
- Board runs: on the T3 Gemstone O1, `git pull && bash scripts/board-test.sh --push --sudo`.
- Good first tasks: board runs, examples under examples/, Turkish guides under docs/tr/.
- Do not commit models, artifacts or vendor tools (see .gitignore).
- By contributing you agree that your contribution is licensed under Apache-2.0.

## Without a board

```bash
bash scripts/board-image-test.sh
```

(add folders of compiled models, `artifacts/<name>/<key>`, to load them too)
runs the committed on-board code with the board's real packages in an emulated
arm64 container (Docker and qemu-user-static; the first run downloads about
1.8 GB). Run it after changes to `gemlift/onboard/`, `board_runtime.py`, a board
profile or `scripts/board-test.sh`. It ends where the accelerator begins, so it
does not replace a board run and writes nothing to `results/`.
