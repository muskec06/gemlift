# 02 — .deb builder

**Goal:** `gemlift package <manifest> <artifact folder>` writes one .deb with the model and the application.

**To do**
- Written in Python without dpkg on the PC; same inputs give the same bytes.
- Depends on the board's Edge AI package in the compiled version, python3-numpy and python3-pil. No pip, nothing in the system's Python folders.
- Copyright file with the model's source and license; no vendor binaries.

**Done when:** check clean; `dpkg-deb` accepts the package; pushed.

**Out of scope:** apt repository, signing, publishing.
