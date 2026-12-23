# 01 — Latency and resources

**Goal:** `gemlift measure <artifact folder> --host <board>` reports how long one inference takes on the board and what it costs.

**To do**
- Timed runs in a session of their own, without the runtime's profiling; the proof of placement stays in a separate profiled session.
- Warm-up runs are not counted. Raw samples are kept; median, p90, min and max are reported.
- CPU time per run and peak memory of the process.
- Every value as a measurement record (CLAUDE.md core rules): board, image, SDK, commit, model SHA256, where it ran, value, unit, sample count.
- A run in emulation or on the CPU is never shown as an accelerator value.

**Done when:** check and `slow` tests clean; pushed.

**Out of scope:** accuracy, power, camera or display time.
