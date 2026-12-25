# gemlift — Project Document

> Planning: claude.ai chat, 23 December 2026. Update this file when the plan changes.

## 1. Summary

gemlift is a command line workflow for Edge AI on the T3 Gemstone O1 board:
compile on a PC, deploy, measure on the board, package. It wraps the vendor
tools and adds what is missing around them: one command per stage, pinned
versions, a check before compile, proof that the accelerator was used, and
packages that install cleanly.

Why: the official SDK covers the OS image (Yocto kernel and bootloader,
Debos Ubuntu rootfs, apt repository) and its documentation covers training and
compiling with ModelMaker, but not compiling your own ONNX model against the
board's exact version. The first Edge AI challenge repository
listed the same pain points: compiled artifacts tied to one SDK version,
system-wide apt installs, accelerator access as root.

Aim of the owners: a useful, visible contribution to the Gemstone community
by Mustafa, Serra and Talha Keceli. Stars and income are not goals.

## 2. Users

- First users: the owners, on their own O1 board.
- Application developers who have an ONNX model and want it running on the
  accelerator.
- People who prepare base packages and images and need a repeatable way to
  ship a model with its application.

## 3. Scope

| In scope | Out of scope |
| --- | --- |
| Model manifest, download and SHA256 check | Training models |
| Pre-compile operator support report | A new compiler or runtime |
| Compile in a pinned vendor container on the PC | Redistributing TI binaries or model zoo files |
| Deploy over SSH, run on the board, verify accelerator use | Building OS images, kernel, bootloader |
| Latency, accuracy and resource measurements with a short report | Cloud inference |
| Packaging model + application as .deb | A GUI |
| Board profiles so other boards can be added later | Other accelerator backends before phase 6 |
| Guides in Turkish and English, examples | |

## 4. Pipeline

```
manifest ─> fetch+verify ─> support report ─> compile (PC, container) ─> artifacts
artifacts ─> deploy (SSH) ─> run on board ─> measure ─> summary ─> package (.deb)
```

Facts (docs/ecosystem.md, 2026-12-23; "documented" = stated by the T3 docs or
challenge-01 README, not yet measured by us, the board run in phase 0 decides):

- Ubuntu 22.04.5, image Minimal v2026.1: documented.
- Edge AI package 11.0 (`SDK: 11_00_00`): documented.
- Python 3.10: the challenge states 3.10+; confirm on the board.
- Accelerator access needs root: documented.
- YOLOX-nano-lite about 10.4 ms per image on the accelerator, mAP@0.5 0.3749
  on 67 images (2026-11-17): documented; first regression baseline. The
  67-image set of that trial is not identified in the README; confirm before phase 3.

## 5. Modules

| Module | Content | Phase |
| --- | --- | --- |
| gemlift/cli.py | typer commands | 0 |
| gemlift/board | profile schema and loader (boards/<id>/profile.yaml) | 0 |
| gemlift/model | manifest schema, fetch, SHA256 | 0 |
| gemlift/onboard | stdlib-only code that runs on the board (doctor, runner, measure) | 0, 2, 3 |
| gemlift/backends/tidl | vendor container, support report, compile | 1 |
| gemlift/deploy | SSH copy, remote run, result pull | 2 |
| gemlift/report | measurement model, summary writer, baseline compare | 3 |
| gemlift/package | .deb builder | 4 |

## 6. Phases and steps

Step files exist for phase 0. The gate step of each phase writes the step
files of the next phase from this list. Every gate needs a green board run.

| Phase | Name | Steps |
| --- | --- | --- |
| 0 | Foundation | ecosystem survey; board profile; model manifest; board test loop + doctor; gate (first board run) |
| 1 | Compile | vendor tool pinning (edgeai-tidl-tools 11_00_06_00, not TIDLRunner: D-012) and container; operator support report; compile sample model; artifact layout + cache; gate |
| 2 | Deploy and run | SSH deploy; on-board runner; accelerator-use proof; non-root run or documented reason; gate (sample runs on the accelerator) |
| 3 | Measure | latency and resource measurement; accuracy against a labelled set; baseline compare and regression exit code; gate (baseline reproduced within tolerance) |
| 4 | Package | .deb layout for model + application; isolated Python environment; install test on a clean image; gate |
| 5 | Guides and upstream | quick start (en, tr); two worked examples; survey-based pull requests to t3gemstone docs (owner approval first); version 0.1.0; gate |
| 6 | Second board | profile interface review; BeagleY-AI profile (same SoC); what a non-TI backend would need (written note only); gate |
| 7 | Wider use | needs no board, so it runs ahead of the open gates (D-059): classification in the package; `try`; classification accuracy; raw YOLOX output; one page per model |
| 8 | Lessons from gemscout | equal thresholds; board facts; YOLO labels; video and camera in the package (D-063) |
| 9 | Small and moving objects | tiles; tracking; counting over lines and in zones; events over the local network (D-068) |
| 10 | New kinds of work | one module per kind of model; smaller command files; depth; two models in a row; odd ones out (D-075) |
| 11 | From your own photos | train classes and objects on Kaggle, Colab or a PC; place of a fault; camera for every application; start with the board; classes from a few photos (D-083) |

## 7. Board loop

See CLAUDE.md "Board loop". Results live in results/<board-id>/. One board is
a single point of failure: every run records image and SDK version so a
changed environment is visible.

## 8. People

Commits come from each person's own GitHub account. Board runs, examples and
the Turkish guides are good first tasks for Serra and Talha; CONTRIBUTING.md
says how.
