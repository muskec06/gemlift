# 01 — One place per kind of model

**Goal:** A new kind of model is one module, not a change in seven.

**To do**
- `gemlift/tasks/`: reading, scoring, drawing, labels and package settings per kind (`Task` in base.py).
- `accuracy`, `try`, `tune`, `package` and `compile` ask the task; no command or manifest changes.

**Done when:** all tests pass unchanged in what they expect; pushed.

**Out of scope:** plug-ins from outside this repository.
