# Phase 5 — older handoff notes

### phase-5/01-guides, 02-upstream-proposals, phase-6/01-interface-review — done (this commit)
- What exists: docs/en, docs/tr, tests/test_guides.py, docs/upstream.md (nothing sent), docs/second-board.md; `compile` refuses an SDK the vendor release is not for (`sdk` in vendor.yaml).
- Next step will use: results/ of the first board run.
- Run: `uv run pytest -q tests/test_guides.py`
- Board: docs/board-setup.md, then `git pull && bash scripts/board-test.sh --push --sudo`; expect `push: OK` and `board-test: OK`.
- Decision: D-044 to D-046. `compile` warns under 0.95 correlation; a stopped gemlift now stops its container.
- Open/problem: owner decisions open: upstream proposals, second board, camera version of the application.

### phase-0/04 follow-up, phase-6/02 profile — awaiting board (this commit)
- What exists: gemlift/onboard/reference.py (`stage`): the board test also runs the compiled model of the image; failed runs put their log into summary.json (`failures`); boards/beagley-ai/profile.yaml.
- Checked with T3's real arm64 packages under QEMU, up to the hardware: docs/ecosystem.md, "Board packages".
- Next step will use: results/ of the first board run; `model yolox-nano-lite-from-image/vendor` says whether the setup works.
- Board: docs/board-setup.md, section "Once" only, then `git pull && bash scripts/board-test.sh --push --sudo`; expect `push: OK` and `board-test: OK`.
- `run`, `measure`, `accuracy` with `--sudo` ask for the board's password (`ask_password` in remote_run.py); doctor reads the image version from `checks.image_file`.
- Photos stored sideways (EXIF) are turned (`open_upright` in preprocess.py); the application gives its results to the user who called sudo. Artifacts compiled before get a new key: compile again.
- Decision: D-047, D-048 (replaces D-045), D-049.

### phase-0/04 emulated board test, phase-5/02 patches — done (this commit)
- What exists: scripts/board-image-test.sh (image in scripts/board-image/); docs/upstream/*.patch against t3gemstone/docs 986321e, nothing sent.
- Next step will use: results/ of the first board run; the owner has no board at hand now.
- Run: `bash scripts/board-image-test.sh` (first run 10 to 20 minutes); expect `board-image-test: OK`.
- Decision: D-051.
- Open/problem: owner approval for patch 1; patch 2 waits for a board run.

### phase-2/02 free input sizes, phase-5/01 third example — done (this commit)
- What exists: `fix_input` in backends/tidl/worker.py; examples/mobilenet-v2 (100 of 100 nodes in emulation, correlation 0.97).
- Next step will use: results/ of the first board run; the owner has no board at hand now.
- Run: `uv run gemlift compile examples/mobilenet-v2/gemlift.yaml` (about 1 minute).
- Decision: D-052, D-053. The owner said not to send the upstream patches for now.
- Open/problem: artifacts compiled before get a new key.

### phase-3/02 agreement for classification — done (this commit)
- What exists: gemlift/agreement.py (`measure_agreement`), command `agreement`; `compile` warns when no node is on the accelerator.
- Next step will use: results/ of the first board run; the owner has no board at hand now.
- Run: `uv run gemlift agreement artifacts/mobilenet-v2/<key> --images examples/datasets/coco-test.yaml`; expect 88 and 97 of 100.
- Decision: D-054.
- Open/problem: 16 bits keep 92 of 100; their cost in time needs a board.

### phase-2/02 follow-up: ten foreign models — done (this commit)
- What exists: default `add_data_convert_ops: 3` in backends/tidl/compiler.py; `run_worker` writes the log while the tools run; `compile` names it; `model support` warns about Loop/If/Scan.
- Next step will use: results/ of the first board run; the owner has no board at hand now.
- Run: `uv run gemlift compile examples/mobilenet-v2/gemlift.yaml`.
- Decision: D-055. Artifacts compiled before get a new key.
- Open/problem: SSD models with `Loop` are refused by the vendor's compiler.

### phase-2/02 follow-up: exports of current PyTorch — done (this commit)
- What exists: `use_known_forms` in backends/tidl/worker.py; `_checked_graph` in cli.py (now also before `compile`); `newest_opset` in the backend interface; export section in docs/*/own-model.md.
- Next step will use: results/ of the first board run; the owner has no board at hand now.
- Run: `uv run pytest -q tests/test_compile.py -k forms`.
- Decision: D-056. Artifacts compiled before get a new key.
- Checked later: four models with the new defaults load in the board's own runtime under emulation, up to `/dev/mem`: `bash scripts/board-image-test.sh artifacts/<name>/<key> ...`. A fresh clone gives the same key.
- Open/problem: GlobalAveragePool over 56x56 stays on the CPU (one node in MobileNet v3 small).

### phase-1/01 `model init`, phase-2/02 `tune`, docs/backlog.md — done (this commit)
- What exists: gemlift/model/create.py (`build_manifest`), gemlift/tune.py (`try_settings`, `choose`), `settings_to_try` in the backend interface.
- Next step will use: results/ of the first board run; without a board, the first row of docs/backlog.md.
- Run: `uv run gemlift tune examples/mobilenet-v2/gemlift.yaml` (about 5 minutes); expect 48, 88 and 92 of 100 and `best: 16 bit`.
- Decision: D-057, D-058.

### phase-7/01 classification in the package — done (this commit)
- What exists: gemlift/apps/shell.py (`App`, `main`) shared by apps/detect.py and apps/classify.py; gemlift/classes.py (`best_classes`, `read_labels`); manifest section `classification`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift package examples/mobilenet-v2/gemlift.yaml artifacts/mobilenet-v2/<key> --version 1.0.0 --maintainer "You <you@example.com>"`
- Decision: D-059, D-060.

### phase-7/02 `try` — done (this commit)
- What exists: gemlift/answers.py (`check`, `image_outputs`, `class_names`, `answer`), command `try --on emulation|cpu|board --draw`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift try examples/mobilenet-v2/gemlift.yaml artifacts/mobilenet-v2/<key> --image photo.jpg`
- Decision: none.

### phase-7/03 accuracy of classification — done (this commit)
- What exists: gemlift/top.py (`folder_classes`, `top_scores`); gemlift/scoring.py (`Test.truth`, `Test.input_id`, `image_outputs`); `compare` judges top_1 and top_5.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy <gemlift.yaml with test_set: photos> artifacts/<name>/<key> --on emulation`
- Decision: D-061.

### phase-7/04 raw YOLOX output — done (this commit)
- What exists: gemlift/boxes.py (`read_boxes(layout, ...)`), `detection.format: yolox`, `score_boxes_on_pc` used by `tune`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy examples/yolox-nano/gemlift.yaml artifacts/yolox-nano/<key> --on cpu` (mAP@0.5 0.489)
- Decision: D-062.
- Open/problem: YOLOX-nano stays unusable in 8 bit (0.008; one scale per channel 0.15); 16 bit gives 0.479 (CPU 0.489), compiled with 4 calibration images and 3 iterations; with 20 and 10 it is too slow.

### phase-7/05 `page` — done (this commit)
- What exists: gemlift/page.py (`model_page`); `try` also writes answers.json.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift page artifacts/yolox-nano-lite/<key>`
- Decision: none.

### phase-8/01 equal thresholds — done (this commit)
- What exists: manifest `detection.accelerator` (`BoxLimits`), `with_limits` in backends/tidl/compiler.py.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml`
- Decision: D-064.

### phase-8/02 what gemscout saw on the board — done (this commit)
- What exists: docs/field-notes.md; the error of a failed run now also shows vendor lines with "failed".
- Next step will use: the same reading code; board results first if results/ has any.
- Run: nothing to run
- Decision: D-063.

### phase-8/03 YOLO labels — done (this commit)
- What exists: `read_yolo` in gemlift/accuracy.py; `preprocessing.antialias`; boxes with a leading batch dimension are read.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy <gemlift.yaml with test_set: folder> artifacts/<name>/<key> --on cpu`
- Decision: D-065.

### phase-8/04 video and camera — done (this commit)
- What exists: gemlift/apps/video.py (`frames`, `ahead`, `watch`, `Page`), video.html; `prepare` in preprocess.py.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `sudo gemlift-yolox-nano-lite /dev/video2 --web 8080` (board, never tried)
- Decision: D-066, D-067.
- Open/problem: a camera's JPEG is decoded and encoded again; gemscout passes it on as is, take that over if the board is too slow.

### phase-9/02 tracking — done (this commit)
- What exists: gemlift/apps/track.py (`Tracker.update`).
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `<program> street.mp4 --track`
- Decision: D-068.

### phase-9/03 counting — done (this commit)
- What exists: gemlift/apps/count.py (`parse_area`, `Counts`); `--only`; lines and sums on the page.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `<program> street.mp4 --count door=0.5,0,0.5,1`
- Decision: D-070.

### phase-9/01 tiles — done (this commit)
- What exists: gemlift/tiles.py (`cut`, `read_tiles`), manifest `detection.tiles`, `--tiles`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy <gemlift.yaml> artifacts/<name>/<key> --on cpu --tiles 2x1`
- Decision: D-068, D-069.

### phase-9/04 events — done (this commit)
- What exists: gemlift/apps/send.py (`Sender`), `--send HOST:PORT`.
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `<program> street.mp4 --count door=0.5,0,0.5,1 --send 192.168.7.1:9000`
- Decision: D-071.

### phase-9/05 pose and 06 segmentation — done (this commit)
- What exists: gemlift/classmap.py (`read_class_map`), gemlift/regions.py (mIoU), apps/segment.py; `format: boxes_points`, `Found.points`, `compile.cpu_from`; examples yolox-pose-tiny-lite and deeplabv3plus-mobilenetv2
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift accuracy examples/yolox-pose-tiny-lite/gemlift.yaml artifacts/yolox-pose-tiny-lite/<key> --on emulation`
- Decision: D-072 to D-074.
- Open/problem: how long the pose model's box step takes on the board's CPU.

### phase-10/01 tasks — done (this commit)
- What exists: gemlift/tasks/ (`Task`, `task_of`, `find_task`), base.py describes what a kind must provide
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run pytest -q tests/test_tasks.py`
- Decision: D-075.

### phase-10/02 commands — done (this commit)
- What exists: gemlift/commands/ (board, model, vendor; common.py: `fail`, `checked_graph`); cli.py 481 lines, was 758; help texts identical
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run gemlift --help`
- Decision: D-076 (depth waits for the owner).

### phase-10/04 chain — done (this commit)
- What exists: gemlift/apps/second.py (`Second`, `second_model`), `build(..., then=)`, `App.about`; readers of applications get the image, not its size
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run pytest -q tests/test_package.py`
- Decision: D-077.
- Open/problem: Two sessions at once on the board's accelerator: untried.

### phase-10/05 odd ones — done (this commit)
- What exists: gemlift/oddness.py (`describe`, `learn`, `load`), tasks/anomaly.py, apps/odd.py (`App.judge` sees all images at once), `compile.outputs` (`with_outputs` in model/graph.py), examples/mobilenet-v2-odd
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run pytest -q tests/test_oddness.py`
- Decision: D-078 to D-080.
- Open/problem: Good for one part per photo in a fixed place, not for loose pieces (docs/en/own-model.md).

### phase-10/03 depth — done (this commit)
- What exists: gemlift/depthmap.py, tasks/depth.py (`compare`), apps/depth.py, examples/midas-small; `places` in classmap.py
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run pytest -q tests/test_depth.py`
- Decision: D-081, D-082 (owner allowed such models and data).
- Open/problem: Weak outdoors (delta_1 0.59), compiled or not. Compiling takes 12 minutes here with three at once.

### phase-11/04 camera — done (this commit)
- What exists: `video.watch_text` and `video.add_options` in apps/video.py; classify.py and odd.py have `_watch`; the page shows `text` and `place`
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run pytest -q tests/test_package.py`
- Decision: -

### phase-11/05 service — done (this commit)
- What exists: `UNIT`, `OPTIONS`, `SCRIPTS` in package.py; `video.Lines` (`--keep MB`)
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run pytest -q tests/test_package.py -k starts_with`
- Decision: D-086.
- Open/problem: Tried with systemd in an Ubuntu 22.04 container: off after installing, retries without a camera, survives an upgrade, gone after purge.

### phase-11/01 train classes — done (this commit)
- What exists: training/classify.py; `model init --like/--test-images` (`settings_like` in model/create.py)
- Next step will use: the same reading code; board results first if results/ has any.
- Run: `uv run pytest -q tests/test_training.py tests/test_create.py`
- Decision: D-083, D-084, D-085.
- Open/problem: Ran on Kaggle with a GPU too; not tried on Colab.
