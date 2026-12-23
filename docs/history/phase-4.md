# Phase 4 — older handoff notes

### phase-4/01-detect-app, 02-deb-builder, 03-install-test — done (this commit)
- What exists: gemlift/apps/detect.py, gemlift/boxes.py (moved out of accuracy.py), gemlift/package.py (`build`), CLI `package`, `slow` test in ubuntu:22.04; board-test also runs models of installed gemlift packages.
- Next step will use: `/usr/bin/gemlift-<name> <images> --draw --out <folder>`.
- Run: `uv run gemlift package examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --version 1.0.0 --maintainer "Name <mail>"`
- Decision: D-041 to D-043.
- Open/problem: the clean install found two faults with Ubuntu's Pillow 9.0.1, both fixed. preprocess.py changed, so artifacts get a new key: compile again.

