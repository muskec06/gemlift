# 02 — On-board runner with proof of where it ran

**Goal:** a module on the board runs a deployed model and says, from the runtime's own records, whether the accelerator did the work.

**To do**
- `python3 -m gemlift.onboard.run`: standard library plus the numpy and ONNX Runtime of the board image, no pip install.
- Vendor knowledge stays in gemlift/backends/tidl/ and is sent along as one file.
- Proof: accelerator timestamps for every compiled subgraph in every run, and the runtime profile's node counts per provider. Fewer subgraphs than compiled is an error, no subgraph is reported as CPU, and a PC run is always "emulation".
- `slow` test: the runner in the container's host emulation.

**Done when:** check and `slow` tests clean; pushed.

**Out of scope:** latency numbers (phase 3).
