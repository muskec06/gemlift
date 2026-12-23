# 03 — Baseline compare

**Goal:** `gemlift compare <new> <baseline>` says whether a measurement got worse; exit code 1 if it did.

**To do**
- Compares measurement files metric by metric with a tolerance per metric, stored with the baseline.
- Refuses to compare different boards, models, inputs, or places the model ran.

**Done when:** check clean; pushed.

**Out of scope:** storing the first real baseline (gate).
