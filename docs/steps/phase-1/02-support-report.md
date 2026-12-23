# 02 — Operator support report

**Goal:** Before a compile, know which operators the accelerator will not take.

**To do**
- New dependency `onnx` (Apache-2.0), PC side only.
- Operator table for release 11_00_06_00 as our own data file in gemlift/backends/tidl/: operator names, status (supported, only in a fused pattern, unsupported when absent) and the few limits we check, with the source link. Facts only, no copied vendor text.
- Backend interface: `support_report(model_path) -> SupportReport`; core code does not know TIDL.
- `gemlift model support <gemlift.yaml>`: needs the fetched model; checks that input name, shape and dtype match the manifest; prints operator counts by status, names of the nodes that stay on the CPU, `--json`.
- The report says "expected": only the compile (03) and a board run prove what runs where.
- Tests with small graphs built in the test; no network.

**Done when:** check clean; the YOLOX-nano example gives a report; pushed.

**Out of scope:** changing the model, compile, estimating speed.
