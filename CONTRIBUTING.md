# Contributing

- Work happens on `main` in small steps; see docs/STATUS.md for the next one.
- Before pushing: `bash scripts/setup.sh && bash scripts/check.sh` must end with `check: OK`.
- Commit from your own GitHub account so your work carries your name.
- Board runs: on the T3 Gemstone O1, `git pull && bash scripts/board-test.sh --push`.
- Good first tasks: board runs, examples under examples/, Turkish guides under docs/tr/.
- Do not commit models, artifacts or vendor tools (see .gitignore).
- By contributing you agree that your contribution is licensed under Apache-2.0.
