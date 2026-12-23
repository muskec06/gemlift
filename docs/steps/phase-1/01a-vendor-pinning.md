# 01a — Vendor tool pinning

**Goal:** The exact vendor files a compile uses are named in the repo and verified on download.

**To do**
- `gemlift/backends/tidl/vendor.yaml`: release 11_00_06_00 (D-012); per file: name, URL, SHA256 (empty until recorded). Files: `tidl_tools.tar.gz` for AM67A, the `onnxruntime_tidl` cp310 x86_64 wheel.
- `gemlift vendor fetch`: downloads into vendor/<backend>/<release>/, verifies SHA256; a file without a recorded hash is refused.
- `gemlift vendor record`: downloads the files that have no hash and writes the hash into vendor.yaml; prints that the source was trusted once. Never replaces a recorded hash.
- `gemlift vendor status`: per file: hash recorded or not, present or not.
- Reuse the download code of gemlift/model/fetch.py (move the shared part out).
- Tests with local file URLs; no network.

**Done when:** check clean; pushed; STATUS names the command for the owner's PC (D-013).

**Out of scope:** container, compile.
