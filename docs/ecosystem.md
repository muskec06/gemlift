# Ecosystem survey

Accessed 2026-12-23. Source: GitHub search API for the org list, READMEs and
docs sources for the rest. Nothing here was tried on a board.

`t3gemstone` has 64 public repositories; most are forks (kernels, autopilots,
RTOSes). Those that touch Edge AI, packaging or deployment (last push):

| Repo | What it does | gemlift |
| --- | --- | --- |
| [ti-am67-edgeai](https://github.com/t3gemstone/ti-am67-edgeai) (2026-11-27) | Builds the on-board runtime as .deb/.whl: ONNX Runtime + TIDL, TFLite, DLR, GStreamer | Use as is; never rebuild the runtime |
| [firmware-o1-edge-ai](https://github.com/t3gemstone/firmware-o1-edge-ai) (2026-11-27) | `t3-edgeai-firmware` .deb: remote core firmware, enables the overlay in /boot/uEnv.txt | Use as is; doctor checks it |
| [docs](https://github.com/t3gemstone/docs) (2026-12-04) | Install, train + compile with ModelMaker, use of compiled models | Adds: bring your own ONNX, pinned versions, proof of accelerator use |
| [edgeai-tensorlab](https://github.com/t3gemstone/edgeai-tensorlab) fork (2025-10-31) | ModelMaker/ModelZoo, `SDK_VER` 11_00_00 | Use as is for training |
| [gemstone-io](https://github.com/t3gemstone/gemstone-io) (2026-12-16) | Python `Model(onnx, artifacts=...)` on the board; falls back to CPU without artifacts | Consumer of gemlift output; candidate for examples |
| [t3-gemstone-o1-simulink](https://github.com/t3gemstone/t3-gemstone-o1-simulink) (2026-12-17) | TIDL Inference block, needs artifacts of the board's TIDL version | Consumer of gemlift output |
| [object-tracker-o1](https://github.com/t3gemstone/object-tracker-o1) (2026-11-26) | Detection + tracking application | Example of an application to package |
| [examples](https://github.com/t3gemstone/examples) (2026-11-03) | Cross-compile and camera examples | No overlap |
| [challenge-01](https://github.com/t3gemstone/challenge-01) (2026-12-23) | Evaluation harness: SHA256 download, per-team venv, runs as root | Same ideas for evaluation, not compile or packaging |
| [package-server](https://github.com/t3gemstone/package-server), [gem-bsp-packages](https://github.com/t3gemstone/gem-bsp-packages) (2026-11-26) | apt repository server; BSP .deb files | Phase 4 output must install next to these |

## TI tools

| Tool | What it does | gemlift |
| --- | --- | --- |
| [edgeai-tidl-tools](https://github.com/TexasInstruments/edgeai-tidl-tools) | Compiler and host emulation. Newest tag 11_02_21_00; 11.0 line: 11_00_06_00, 11_00_07_00, 11_00_08_00 | Phase 1 backend |
| [edgeai-tidlrunner](https://github.com/TexasInstruments/edgeai-tidlrunner) (BSD-3 text, 2026-12-11) | CLI over tidl-tools: compile, infer, benchmark, model inspector; branches r11.1, r11.2, r11.2.16 | Overlaps phases 1 and 3; see below |

## Versions

- Board reference: T3 Gemstone OS Minimal v2026.1 (Ubuntu 22.04), package
  `t3-gem-o1-edgeai` 11.0; its environment prints `SDK: 11_00_00`
  ([docs, "Referans ortam"](https://github.com/t3gemstone/docs/blob/main/tr/competitions/t3-gemstone-challenge/edge-ai/task.mdx)).
- [TI table](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_00_08_00/docs/version_compatibility_table.md):
  AM67A with SDK 11.0 matches 11_00_06_00 as shipped; 11_00_08_00 needs a C7x
  firmware patch for its new features; 11_00_07_00 is for SDK 10.1. Default: 11_00_06_00.
- Accelerator access is documented as root only (`source /opt/t3-edgeai-env`).

## What is left for gemlift

- TIDLRunner has no 11.0 branch, its docs advise against mixing versions, and
  it is pip-installed on the board. So: call edgeai-tidl-tools 11_00_06_00
  directly; reuse TIDLRunner only when the board image moves to 11.1 or later.
- Not covered by any tool found: compile pinned to the board's own version,
  proof that the accelerator ran, a no-install runner on the board, a recorded
  baseline, model + application as one .deb.
- `software-dl.ti.com` (tidl-tools, model zoo) refuses `curl` with 403 but
  serves gemlift's own download, also from cloud sessions (D-020).

## Board packages

Read on 2026-12-23 from `https://packages.t3gemstone.org/apt` (`gemstone jammy`),
hashes checked against the repository's index. On a PC, not on a board.

- `t3-gem-o1-edgeai` 11.0-3 brings `/opt/t3-edgeai-env`, wheels in
  `/opt/whl_packages` (ONNX Runtime 1.15.0 with TIDL, TFLite 2.12.0, DLR 1.13.0),
  TI's sample applications and 14 compiled models in `/opt/model_zoo`, one of
  them YOLOX-nano-lite. Its post-install step runs `pip3 install "numpy<2"` with
  the wheels, system-wide: numpy comes from PyPI, not from Ubuntu.
- The environment file prints two lines and says `SDK: 11_00_00`.
- `t3-edgeai-firmware` 11.0.1 links `j722s-c71_0-fw` and `j722s-c71_1-fw` and adds
  the O1's overlay to `/boot/uEnv.txt` by itself if the overlay file is there.
- `arm-tidl-j722s` 11.0.0-2 has `/usr/lib/libtidl_onnxrt_EP.so` and
  `/usr/lib/libvx_tidl_rt.so`.
- The compiled network of the sample YOLOX-nano-lite and ours start with the same
  signature and format number. Its log names tools and C7x firmware 11_00_00_00.
- These packages were installed in an arm64 Ubuntu 22.04 container under QEMU,
  with an O1 device tree name. gemlift's doctor finds every package, library and
  file of the profile. ONNX Runtime loads both the sample model (283 of 283 nodes
  offered to the accelerator) and ours (280 of 280), then stops where the hardware
  begins: `Unable to open /dev/mem`. gemlift's .deb installs there with its real
  dependencies and is removed without leftovers. This shows that versions and
  paths fit; it does not show that anything runs on the board.
- In the same container `board-test.sh --push --sudo` was run as user `gemstone`
  with sudo's password, and `gemlift run` and `measure` from the PC over SSH. With
  the accelerated parts taken out, the sample runs in the board's ONNX Runtime and
  is reported as `cpu`, with profile and timing.
- T3's image gives `gemstone` sudo with a password and writes its version to
  `/etc/issue.net` (`distro/distro.yaml` and `setup-user.sh` in the sdk repository).
