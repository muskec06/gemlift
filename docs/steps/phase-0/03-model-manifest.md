# 03 — Model manifest

**Goal:** A model is described by data before anything is compiled.

**To do**
- `gemlift/model/`: pydantic model for `gemlift.yaml` (name, task, source url, sha256, license, format: onnx, input name/shape/dtype, preprocessing: mean/scale/color order, target board id, optional calibration set path, optional labelled test set path).
- `gemlift model check <gemlift.yaml>`: validates the file, prints what is missing; exit code 0/1.
- `gemlift model fetch <gemlift.yaml>`: downloads to models/ (git-ignored), verifies SHA256, refuses on mismatch; no re-download when the hash matches.
- `examples/yolox-nano/gemlift.yaml` for the baseline sample named in PROJECT.md section 4 (URL and hash from the survey; if not public, pick the closest public model and record why).
- Tests with a local file URL and a tiny dummy file; no network in tests.

**Done when:** check clean; example manifest passes `model check`; pushed.

**Out of scope:** reading ONNX graphs, compile, support report.
