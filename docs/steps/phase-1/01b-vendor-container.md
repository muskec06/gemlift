# 01b — Recorded hashes and container

**Goal:** A container that can import the vendor ONNX Runtime, built from verified files only.

**Needs:** recorded hashes (01a) and a running Docker daemon (cloud session: start `dockerd` first).

**To do**
- `gemlift/backends/tidl/container/Dockerfile`: Python 3.10 (D-023), pinned Python packages; vendor files are mounted from vendor/, never copied into an image layer (D-003).
- `gemlift vendor check` (`slow`): in the container, ONNX Runtime lists the TIDL compilation provider.

**Done when:** check clean; one successful run is recorded in the handoff note.

**Out of scope:** compiling a model.
