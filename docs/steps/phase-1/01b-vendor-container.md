# 01b — Recorded hashes and container

**Goal:** A container that can import the vendor ONNX Runtime, built from verified files only.

**Needs:** vendor.yaml with hashes, recorded and pushed from the owner's PC (01a).

**To do**
- `gemlift/backends/tidl/Dockerfile`: Ubuntu 22.04, Python 3.10, pinned Python packages; vendor files are mounted from vendor/, never copied into an image layer (D-003).
- `gemlift vendor check` (`slow`): in the container, ONNX Runtime lists the TIDL compilation provider.

**Done when:** check clean; the owner's PC run is recorded in the handoff note.

**Out of scope:** compiling a model.
