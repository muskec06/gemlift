# 04 — Artifact layout and cache

**Goal:** Compiled artifacts identify themselves and are not rebuilt without need.

**To do**
- artifacts/<name>/<key>/ with `artifact.json`: model SHA256, manifest, board id, SDK, vendor release and hashes, gemlift commit, options, file list with SHA256.
- `<key>` is a hash of everything that changes the output; same key means "already compiled".
- Reader that verifies the files and refuses artifacts of another SDK or board. It also runs on the board: standard library only.
- Tests with dummy artifacts.

**Done when:** check clean; pushed.

**Out of scope:** deploy, compile itself (03 calls this).
