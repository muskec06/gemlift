# Permanent decisions

Every session reads this. One line: `D-NNN | date | step | decision | reason`.
A changed decision is not deleted; append "→ replaced by D-MMM".

| No | Date | Step | Decision | Reason |
| --- | --- | --- | --- | --- |
| D-001 | 2026-12-23 | planning | gemlift wraps vendor tools (edgeai-tidl-tools, TIDLRunner); no own compiler or runtime | TI already ships them; the gap is the workflow around them |
| D-002 | 2026-12-23 | planning | License Apache-2.0; copyright Mustafa Keceli, Serra Keceli, Talha Keceli | Same license as the t3gemstone repos; eases upstream contribution |
| D-003 | 2026-12-23 | planning | Vendor binaries, model zoo files and SDK images are downloaded at setup, never committed or redistributed | Their licenses; repo stays small |
| D-004 | 2026-12-23 | planning | No OS image, kernel or bootloader work here; such changes go upstream | The official SDK owns it |
| D-005 | 2026-12-23 | planning | Success gate of every phase is a green run on the real board, recorded in results/ | Owner's choice; objective and fast |
| D-006 | 2026-12-23 | planning | Board-side code: Python 3.10, standard library only; PC side Python >= 3.10 | Board image ships 3.10; no pip on the board |
| D-007 | 2026-12-23 | planning | Board loop: owner runs scripts/board-test.sh --push; results come back through git; self-hosted runner maybe later | Sessions cannot reach the board; simplest setup |
| D-008 | 2026-12-23 | planning | Gemstone O1 first; other boards only through boards/<id>/ profiles and gemlift/backends/, second board in phase 6 | Abstraction from one example is unreliable |
| D-009 | 2026-12-23 | planning | runbrief is not a dependency; may be used as an optional developer tool once tried on a real build log | Untested so far |
| D-010 | 2026-12-23 | planning | Independent project: no "official" wording; publishing outside the repo needs the owner's approval | Avoids confusion with T3 Foundation and TI |
| D-011 | 2026-12-23 | planning | Repo in English; user guides also in Turkish under docs/tr/ | Main audience is the Turkish Gemstone community |
| D-012 | 2026-12-23 | 0/01 | TIDL backend targets edgeai-tidl-tools 11_00_06_00 directly; TIDLRunner only if the board image moves to 11.1+ | Board runs SDK 11.0; TIDLRunner branches start at 11.1 and versions must match |
| D-013 | 2026-12-23 | 0/01 | Vendor downloads and `slow` tests run on the owner's PC, not in cloud sessions | software-dl.ti.com answers 403 to cloud sessions → replaced by D-020 |
| D-014 | 2026-12-23 | 0/03 | Example model is the YOLOX authors' yolox_nano.onnx (Apache-2.0), not TI's YOLOX-nano-lite | TI file could not be downloaded here to record its hash; the lite manifest is added from the owner's PC before phase 3 → replaced by D-021 |
| D-015 | 2026-12-23 | 0/04 | Board side reads profile.yaml with a small strict reader (gemlift/onboard/profile.py), tested against PyYAML | No PyYAML on the board (D-006); one profile file, not two |
| D-016 | 2026-12-23 | 0/04 | board-test verdict is FAIL only on a failed item; version mismatch, no root access and unknown values are warnings; nothing is recorded without a device tree | A PC run can never become a board result |
| D-017 | 2026-12-23 | 0/05a | Phase 1 steps that need no board start before the phase 0 gate; the gate still closes phase 0 | Work does not stall on the board; D-005 unchanged |
| D-018 | 2026-12-23 | 1/02 | Support report has three states (accelerator, doubtful, cpu) and is always labelled "expected"; the operator table is our own YAML of facts per tidl-tools release | Documentation cannot prove placement; no vendor text copied |
| D-019 | 2026-12-23 | 1/02 | New PC-side dependency onnx (Apache-2.0); only gemlift/model/graph.py imports it | Needed to read models; one place to change |
| D-020 | 2026-12-23 | 1/01a | Vendor downloads and `slow` tests can run in cloud sessions as well as on the owner's PC | D-013 was wrong: the server refuses curl only; gemlift's own download works, and Docker can be started |
| D-021 | 2026-12-23 | 1/01a | Two example models: YOLOX-nano (Apache-2.0) and TI's YOLOX-nano-lite; the lite model is the sample for compile and baseline | Its SHA256 could be recorded after all |
| D-022 | 2026-12-23 | 1/01a | Vendor hashes live in vendor.sha256 next to vendor.yaml; recorded once, never overwritten by a command | A changed vendor file must be noticed |
| D-023 | 2026-12-23 | 1/01b | Container base is python:3.10-slim-bookworm by digest with hash-pinned packages, not Ubuntu 22.04 | No apt step, so the image is reproducible; the vendor files load in it, verified with `vendor check` |
| D-024 | 2026-12-23 | 1/03a | Artifacts are identified by a key over all inputs (model, manifest, vendor hashes, image, options), not by output bytes | The vendor's net.bin contains leftover memory addresses and differs between equal runs |
| D-025 | 2026-12-23 | 1/03a | Manifest gets an optional `compile` section: vendor options passed on as they are, plus files with SHA256 | YOLOX-nano-lite needs TI's detection settings; core code stays free of TIDL names |
| D-026 | 2026-12-23 | 1/03a | Container commands stop after 30 minutes and get 2 GB of shared memory | The compiler loops forever on nano-lite without D-025 and dies on Docker's 64 MB default |
| D-027 | 2026-12-23 | 1/03b | Pillow (MIT-CMU) is allowed for reading images: in the compile container and as a development dependency for tests | Owner's decision; permissive license, not on the CLAUDE.md list |
| D-028 | 2026-12-23 | 1/03b | Calibration uses 20 COCO val2017 images: a list of URLs and SHA256 in examples/datasets/, files downloaded, never committed | Owner's decision; the images have mixed licenses |
| D-029 | 2026-12-23 | 1/03b | Accuracy is never measured on the calibration images | The compiler has seen them; the result would look too good |
| D-030 | 2026-12-23 | 1/03b | Detection models are checked in emulation by matching confident boxes (same label, IoU 0.5), others by correlation | The accelerator suppresses overlapping boxes and pads to 200 rows, so rows do not line up with the CPU's |
| D-031 | 2026-12-23 | 2/01 | Phase 2 steps that need no board start before the gates of phases 0 and 1; one later board run serves all three gates | Owner: leave the board for later and continue |
| D-032 | 2026-12-23 | 2/01 | Deploy uses the PC's own ssh and tar, everything on the board under ~/.gemlift, on-board code sent along by content hash | No clone or install needed on the board; no SSH library, no stored password |
| D-033 | 2026-12-23 | 2/02 | On-board code may import the numpy and ONNX Runtime that the board image ships; still no pip install. The vendor half is one file in the backend (gemlift/backends/<id>/board_runtime.py), sent along by deploy | Running a model needs the runtime; refines D-006 and keeps vendor names inside gemlift/backends/ |
| D-034 | 2026-12-23 | 2/02 | "Ran on the accelerator" needs timestamps for every compiled part in every run and matching node counts in the runtime's profile; contradictions are errors; without a known board it is "emulation" | A silent fall back to the CPU must not pass |
| D-035 | 2026-12-23 | 2/03 | Images are preprocessed on the PC and sent as .npy; Pillow and numpy (BSD) become normal PC-side dependencies | No Pillow needed on the board; one preprocessing implementation |
| D-036 | 2026-12-23 | 2/04 | board-test runs every deployed model, as the normal user and with --sudo again as root; not reaching the accelerator is a warning for the user and a FAIL for root | One board run answers gates 0, 1 and 2 and shows whether root is needed |
| D-037 | 2026-12-23 | 3/01 | Timing uses a session without profiling, after the profiled one that proves the placement; latency is wall time of one runtime call | Profiling costs time; preprocessing on the PC is not part of on-board latency |
| D-038 | 2026-12-23 | 3/02 | Accuracy set: 100 COCO val2017 images after the 20 for calibration, by image id; labels (CC BY 4.0) downloaded, never committed | Fixed, repeatable, unseen by the compiler; the 67-image set of the T3 trial is not identified |
| D-039 | 2026-12-23 | 3/02 | Own mAP code with COCO rules (numpy only), checked against pycocotools | No compiled dependency; same values to 1e-9 |
| D-040 | 2026-12-23 | 3/03 | Baselines are YAML files with their own tolerances (latency median 5%, mAP 2% relative); different board, model, input, user or placement is refused | First values are a guess; the gate sets them from repeated board runs |
| D-041 | 2026-12-23 | 4/01 | The packaged application finds objects in a folder of images; camera and live display are not included | Needs no extra hardware; the owner said to go on without choosing and can still choose a camera version |
| D-042 | 2026-12-23 | 4/01 | Packaged applications may use Ubuntu 22.04's python3-numpy and python3-pil through Depends; everything else is private under /usr/lib/gemlift-<name>, no venv and no pip | A venv would need downloads on the board; private code cannot clash with system packages |
| D-043 | 2026-12-23 | 4/02 | gemlift writes the .deb itself; it depends on the board's Edge AI package within the compiled minor version (>= 11.0, << 11.1~) | Works on PCs without dpkg; apt refuses a model compiled for another SDK |
| D-044 | 2026-12-23 | 5/01 | Guides live in docs/en and docs/tr with identical command blocks; a test compares them and checks every command and option against the CLI | Translations and guides go stale silently otherwise |
| D-045 | 2026-12-23 | 6/01 | No BeagleY-AI profile for now; interface review and backend note only | Public sources say its images do not use the accelerator; a profile would promise what cannot run → replaced by D-048 |
| D-046 | 2026-12-23 | 5/01 | `compile` warns when an output correlates under 0.95 with the CPU; it still succeeds | YOLOX-nano has 0.80 and finds nothing; the number alone did not show that |
| D-047 | 2026-12-23 | 0/04 | The board test also runs the compiled YOLOX-nano-lite that comes with the board's package, named in the profile | First run needs no PC step; separates a fault in the setup from one in our compile |
| D-048 | 2026-12-23 | 6/02 | BeagleY-AI profile for T3's image of that board, unmeasured fields under `confirm`; `default: true` marks the board assumed when none is recognised | T3's repository has a kernel with the Edge AI overlay for it, so D-045's reason was wrong |
| D-049 | 2026-12-23 | 2/03 | `--sudo` from the PC asks for the board's sudo password when needed and passes it over SSH to sudo's standard input; never an argument, a file or a log | T3's image has no passwordless sudo, and asking users to enable it would weaken their board |
| D-050 | 2026-12-23 | 4/01 | Images are turned as their EXIF note says, everywhere an image is read; boxes refer to the turned image | Phones store photos sideways: 1 of 51 boxes was found before, 51 after |
| D-051 | 2026-12-23 | 0/04 | scripts/board-image-test.sh runs the on-board code against T3's real packages under QEMU; never part of check.sh, never counted as a board run | No board at hand; it found the missing sudo password and the unreadable failure reason that tests with stand-ins had missed |
| D-052 | 2026-12-23 | 2/02 | A free input size in the model, mostly the batch, is set to the manifest's before compiling; `model support` accepts it | The TIDL compiler silently leaves every node of such a model on the CPU: 0 of 104 before, 100 of 100 after |
| D-053 | 2026-12-23 | 5/01 | Third example: MobileNet v2 from the ONNX model zoo (Apache-2.0), one scale per channel | The guide's own-model example is a model that fails; one other task that works was missing |
| D-054 | 2026-12-23 | 3/02 | `gemlift agreement` counts how often a classification model keeps the CPU's best class, on 100 images; not part of `compile` | Needs no labels, ImageNet's terms are restricted; on 10 images the order of two settings came out wrong |
| D-055 | 2026-12-23 | 2/02 | `add_data_convert_ops: 3` is a default compile option, though the vendor calls it experimental | Without it the 8-bit compiler loops forever when a part for the accelerator ends in a ReLU; both models in the board's own packages are built with it; mAP and offload of the examples did not get worse |
