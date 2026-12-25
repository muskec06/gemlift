# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import io
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest
from PIL import Image

from gemlift.backends.tidl import toolchain
from gemlift.download import file_sha256
from gemlift.model.manifest import ClassificationOutput, LabelFile, ModelManifest, load_manifest
from gemlift.onboard.artifact import write_record
from gemlift.package import PackageError, _ar, _tar, build, next_minor  # pyright: ignore[reportPrivateUsage]

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "yolox-nano-lite" / "gemlift.yaml"
MODELS = ROOT / "models"
OWNER = "Ada Lovelace <ada@example.com>"
# One accelerated part that always finds the same two boxes in the 416 x 416 input, and vendor noise.
RUNTIME = """
import json, os
import numpy
__version__ = "fake"
os.write(1, b"vendor noise\\n")
class SessionOptions: pass
def get_available_providers(): return ["TIDLExecutionProvider", "CPUExecutionProvider"]
class InferenceSession:
    def __init__(self, model, settings, providers, provider_options):
        self.prefix, self.runs = getattr(settings, "profile_file_prefix", None), 0
    def get_outputs(self): return []
    def run(self, _, inputs):
        self.runs += 1
        return [numpy.array([[0, 0, 104, 104, 0.9], [200, 0, 300, 90, 0.2]]), numpy.array([0, 79])]
    def get_TI_benchmark_data(self): return {"ts:subgraph_0_proc_start": 1000, "ts:subgraph_0_proc_end": 5000}
    def end_profiling(self):
        event = {"cat": "Node", "name": "n_kernel_time", "args": {"provider": "TIDLExecutionProvider"}}
        with open(self.prefix + ".json", "w") as file: json.dump([event] * self.runs, file)
        return self.prefix + ".json"
"""


@pytest.fixture
def manifest() -> ModelManifest:
    return load_manifest(EXAMPLE)


@pytest.fixture
def artifact(tmp_path: Path, manifest: ModelManifest) -> Path:
    folder = tmp_path / "artifact"
    folder.mkdir()
    (folder / "model.onnx").write_bytes(b"model")
    record: dict[str, Any] = {"name": manifest.name, "key": "abc", "board": "t3-gem-o1", "sdk": "11.0"}
    record |= {"input": manifest.input.model_dump(mode="json"), "result": {"subgraphs": 1}}
    record |= {"preprocessing": manifest.preprocessing.model_dump(mode="json")}
    write_record(folder, {**record, "model_sha256": manifest.source.sha256})
    return folder


@pytest.fixture
def installed(tmp_path: Path, manifest: ModelManifest, artifact: Path) -> Path:
    """The package's files, unpacked with the system's own tools."""
    package = build(manifest, artifact, "1.0.0", OWNER, tmp_path, MODELS)
    if shutil.which("dpkg-deb") is None:
        pytest.skip("needs dpkg-deb")
    subprocess.run(["dpkg-deb", "--extract", str(package), str(tmp_path / "root")], check=True)
    return tmp_path / "root"


def test_same_input_same_bytes(tmp_path: Path, manifest: ModelManifest, artifact: Path) -> None:
    first = build(manifest, artifact, "1.0.0", OWNER, tmp_path / "a", MODELS)
    assert first.name == "gemlift-yolox-nano-lite_1.0.0_all.deb"
    assert first.read_bytes() == build(manifest, artifact, "1.0.0", OWNER, tmp_path / "b", MODELS).read_bytes()


def test_debian_accepts_it(tmp_path: Path, installed: Path) -> None:
    package = str(next(tmp_path.glob("*.deb")))
    show = ["dpkg-deb", "--field", package, "Package", "Depends"]
    fields = subprocess.run(show, check=True, capture_output=True, text=True).stdout
    assert "Package: gemlift-yolox-nano-lite\n" in fields
    assert "t3-gem-o1-edgeai (>= 11.0), t3-gem-o1-edgeai (<< 11.1~)" in fields
    assert os.access(installed / "usr/bin/gemlift-yolox-nano-lite", os.X_OK)
    notice = (installed / "usr/share/doc/gemlift-yolox-nano-lite/copyright").read_text()
    assert "License: BSD-3-Clause\nComment: Compiled from https://software-dl.ti.com" in notice
    assert not list(installed.rglob("*.so*"))  # no vendor libraries


def test_starts_with_the_board_when_asked(tmp_path: Path, installed: Path) -> None:
    name = "gemlift-yolox-nano-lite"
    unit = installed / f"usr/lib/systemd/system/{name}.service"
    assert not list(installed.rglob("*.wants"))  # off after installing
    assert (installed / f"etc/default/{name}").read_text().endswith('OPTIONS="/dev/video2"\n')
    package = next(tmp_path.glob("*.deb"))
    subprocess.run(["dpkg-deb", "--control", str(package), str(tmp_path / "about")], check=True)
    assert (tmp_path / "about" / "conffiles").read_text() == f"/etc/default/{name}\n"
    for script in ("postinst", "prerm", "postrm"):
        subprocess.run(["sh", "-n", str(tmp_path / "about" / script)], check=True)
        assert os.access(tmp_path / "about" / script, os.X_OK)
    if shutil.which("systemd-analyze") is None:
        pytest.skip("needs systemd-analyze")
    text = unit.read_text().replace(f"/usr/bin/{name}", str(installed / "usr/bin" / name))
    (copy := tmp_path / unit.name).write_text(text)
    done = subprocess.run(["systemd-analyze", "verify", "--man=no", str(copy)], capture_output=True, text=True)
    assert (done.returncode, unit.name in done.stderr) == (0, False), done.stderr


def test_the_application(tmp_path: Path, installed: Path) -> None:
    (tmp_path / "runtime").mkdir()
    (tmp_path / "runtime" / "onnxruntime.py").write_text(RUNTIME)
    images = tmp_path / "images"
    images.mkdir()
    (images / "json.py").write_text("raise RuntimeError('the current folder is searched')")
    Image.new("RGB", (832, 416)).save(images / "street.png")
    base = installed / "usr/lib/gemlift-yolox-nano-lite"
    command = [sys.executable, "-B", str(base / "start.py"), "--package", str(base)]
    environment = {**os.environ, "PYTHONPATH": str(tmp_path / "runtime")}

    def start(*arguments: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([*command, *arguments], cwd=images, env=environment, capture_output=True, text=True)

    done = start(".", "--draw", "--out", "result")
    assert done.stdout == "ran on: emulation\nstreet.png: person 0.90\nwritten: result/detections.json\n", done.stderr
    result = json.loads((images / "result" / "detections.json").read_text())
    # The 416 input holds the image at half size.
    assert result["images"][0]["objects"] == [{"class": "person", "score": 0.9, "box": [0.0, 0.0, 208.0, 208.0]}]
    assert Image.open(images / "result" / "street.boxes.png").getpixel((1, 1)) == (255, 64, 0)
    assert "vendor noise" in (images / "result" / "log.txt").read_text()
    assert "toothbrush 0.20" in start("street.png", "--min-score", "0.1").stdout

    assert "street.png: nothing" in start("street.png", "--only", "car").stdout
    assert "does not know cat fish; it knows person," in start("street.png", "--only", "cat fish").stderr

    (base / "model" / "model.onnx").write_bytes(b"changed")
    done = start("street.png")
    assert (done.returncode, done.stdout) == (1, "")
    assert "model.onnx changed" in done.stderr


# Six frames at two per second; a camera gives them until the program stops.
CV2 = """
import io, itertools
import numpy
from PIL import Image
CAP_V4L2 = CAP_PROP_FOURCC = CAP_PROP_FRAME_WIDTH = CAP_PROP_FRAME_HEIGHT = CAP_PROP_BUFFERSIZE = 0
CAP_PROP_FPS = IMWRITE_JPEG_QUALITY = 1
def VideoWriter_fourcc(*_): return 0
class VideoCapture:
    def __init__(self, source, *_):
        self.known, self.left = "missing" not in source, itertools.count() if "/dev/" in source else iter(range(6))
    def isOpened(self): return self.known
    def set(self, *_): pass
    def get(self, _): return 2.0
    def read(self):
        number = next(self.left, None)
        return number is not None, numpy.full((416, 832, 3), (number or 0) % 200, numpy.uint8)
    def release(self): pass
def imencode(_, pixels, __):
    file = io.BytesIO(); Image.fromarray(pixels).save(file, "JPEG")
    return True, numpy.frombuffer(file.getvalue(), numpy.uint8)
"""


def test_the_application_for_videos(tmp_path: Path, installed: Path) -> None:
    modules = tmp_path / "runtime"
    modules.mkdir()
    (modules / "onnxruntime.py").write_text(RUNTIME)
    base = installed / "usr/lib/gemlift-yolox-nano-lite"
    command = [sys.executable, "-B", str(base / "start.py"), "--package", str(base), "--out", "result"]
    environment = {**os.environ, "PYTHONPATH": str(modules)}

    def start(*arguments: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([*command, *arguments], cwd=tmp_path, env=environment, capture_output=True, text=True)

    def lines() -> list[dict[str, Any]]:
        return [json.loads(line) for line in (tmp_path / "result" / "detections.jsonl").read_text().splitlines()]

    (modules / "cv2.py").write_text("raise ImportError")
    assert "need OpenCV: sudo apt install python3-opencv" in start("street.mp4").stderr
    (modules / "cv2.py").write_text(CV2)
    done = start("street.mp4")
    assert done.stdout.startswith("ran on: emulation\n6 frames, "), done.stderr
    head, *entries = lines()
    assert head == {"model": "yolox-nano-lite", "ran_on": "emulation"}
    assert [entry["seconds"] for entry in entries] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    assert entries[5]["objects"] == [{"class": "person", "score": 0.9, "box": [0.0, 0.0, 208.0, 208.0]}]
    done = start("street.mp4", "--tiles", "2x1", "--count", "all=0,0,1,0,1,1,0,1")
    assert "\nall: entered 2 person; now 2 person\nwritten: result/counts.json\n" in done.stdout, done.stderr
    # The same box in both tiles: two objects, the left one numbered 1.
    entries = lines()[1:]
    assert [item["id"] for item in entries[5]["objects"]] == [1, 2]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.settimeout(10)
        there = f"127.0.0.1:{receiver.getsockname()[1]}"
        done = start("street.mp4", "--count", "all=0,0,1,0,1,1,0,1", "--send", there)
        assert done.returncode == 0, done.stderr
        event = json.loads(receiver.recv(2000))
    assert event.pop("time") > 1e9
    assert event == {"model": "yolox-nano-lite", "area": "all", "event": "entered", "class": "person", "id": 1}
    assert "--send needs --count" in start("street.mp4", "--send", there).stderr
    assert "is not NAME=x,y,x,y" in start("street.mp4", "--count", "door").stderr
    assert "missing.mp4: cannot be opened as a video" in start("missing.mp4").stderr
    assert "--draw is for images" in start("street.mp4", "--draw").stderr

    done = start("/dev/video2", "--seconds", "0.3")
    assert done.returncode == 0, done.stderr
    numbers = [entry["frame"] for entry in lines()[1:]]
    assert numbers == sorted(set(numbers))
    assert numbers[-1] > len(numbers)  # old frames were left out

    camera = subprocess.Popen([*command, "/dev/video2", "--web", "0"], cwd=tmp_path, env=environment, stdout=-1)
    assert camera.stdout is not None
    try:
        assert camera.stdout.readline() == b"ran on: emulation\n"
        address = "http://127.0.0.1:" + camera.stdout.readline().split(b":")[-1].split(b"/")[0].decode()
        assert b"<canvas" in urlopen(f"{address}/", timeout=10).read()
        with urlopen(f"{address}/frames", timeout=10) as stream:
            about, jpeg = (int.from_bytes(stream.read(4), "big") for _ in range(2))
            assert json.loads(stream.read(about))["objects"][0]["class"] == "person"
            assert Image.open(io.BytesIO(stream.read(jpeg))).size == (832, 416)
        with pytest.raises(HTTPError):
            urlopen(f"{address}/start.py", timeout=10)
        camera.send_signal(signal.SIGINT)
        assert b"per second\nwritten: result/detections.jsonl" in camera.communicate(timeout=30)[0]
        assert camera.returncode == 0
    finally:
        camera.kill()


# The first model finds a person at the left and one too small to ask about; the second says what it is.
BOTH = RUNTIME.replace("self.prefix, self.runs =", "self.second = '/then/' in model; self.prefix, self.runs =").replace(
    "        return [numpy.array(",
    """        with open("asked.txt", "a") as file: file.write("2" if self.second else "1")
        if self.second: return [numpy.array([[0.0, float(inputs["input"].mean() > 0)]])]
        return [numpy.array(""",
)


def second_example(tmp_path: Path) -> tuple[ModelManifest, Path]:
    manifest = load_manifest(ROOT / "examples" / "mobilenet-v2" / "gemlift.yaml")
    labels = tmp_path / "models" / manifest.name / "names.txt"
    labels.parent.mkdir(parents=True)
    labels.write_text("dark, black\nbright\n")
    file = LabelFile(url=labels.as_uri(), sha256=file_sha256(labels), license="MIT")
    manifest = manifest.model_copy(update={"classification": ClassificationOutput(output="logits", labels=file)})
    folder = tmp_path / "second"
    folder.mkdir()
    (folder / "model.onnx").write_bytes(b"second")
    record: dict[str, Any] = {"name": manifest.name, "key": "def", "board": "t3-gem-o1", "sdk": "11.0"}
    record |= {part: getattr(manifest, part).model_dump(mode="json") for part in ("input", "preprocessing")}
    write_record(folder, {**record, "result": {"subgraphs": 1}, "model_sha256": manifest.source.sha256})
    return manifest, folder


def test_two_models_in_a_row(tmp_path: Path, manifest: ModelManifest, artifact: Path) -> None:
    second = second_example(tmp_path)
    package = build(manifest, artifact, "1.0.0", OWNER, tmp_path, tmp_path / "models", second)
    assert package.name == "gemlift-yolox-nano-lite-mobilenet-v2_1.0.0_all.deb"
    if shutil.which("dpkg-deb") is None:
        pytest.skip("needs dpkg-deb")
    subprocess.run(["dpkg-deb", "--extract", str(package), str(tmp_path / "root")], check=True)
    notice = (tmp_path / f"root/usr/share/doc/{package.name.partition('_')[0]}/copyright").read_text()
    assert "/then/*\nCopyright: the authors of the model\nLicense: Apache-2.0" in notice
    assert "/then.json\nCopyright: the authors of the label file\nLicense: MIT" in notice
    modules = tmp_path / "runtime"
    modules.mkdir()
    (modules / "onnxruntime.py").write_text(BOTH)
    # The video's frames get brighter only slowly: the person stays dark.
    (modules / "cv2.py").write_text(CV2)
    picture = Image.new("RGB", (832, 416))
    picture.paste((255, 255, 255), (0, 0, 208, 208))
    picture.save(tmp_path / "street.png")
    base = tmp_path / "root/usr/lib" / package.name.partition("_")[0]
    command = [sys.executable, "-B", str(base / "start.py"), "--package", str(base), "--out", "result"]
    environment = {**os.environ, "PYTHONPATH": str(modules)}

    def start(*arguments: str) -> str:
        (tmp_path / "asked.txt").unlink(missing_ok=True)
        done = subprocess.run([*command, *arguments], cwd=tmp_path, env=environment, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return done.stdout

    said = "ran on: emulation\nthen mobilenet-v2, ran on: emulation\n"
    assert start("street.png", "--draw").startswith(f"{said}street.png: person 0.90 (bright 0.73)\n")
    result = json.loads((tmp_path / "result" / "detections.json").read_text())
    assert result["then"] == {"model": "mobilenet-v2", "ran_on": "emulation"}
    assert result["images"][0]["objects"][0]["then"] == {"class": "bright", "probability": 0.7311}

    assert start("street.mp4").startswith(said)
    assert (tmp_path / "asked.txt").read_text().count("2") == 1 + 6  # the check, then each frame
    start("street.mp4", "--track")
    head, *frames = map(json.loads, (tmp_path / "result" / "detections.jsonl").read_text().splitlines())
    assert head["then"]["ran_on"] == "emulation"
    assert frames[5]["objects"][0]["then"] == {"class": "dark", "probability": 0.5}
    assert (tmp_path / "asked.txt").read_text().count("2") == 1 + 3  # sights 1, 2 and 4


def test_two_models_that_do_not_fit(tmp_path: Path, manifest: ModelManifest, artifact: Path) -> None:
    second, folder = second_example(tmp_path)
    with pytest.raises(PackageError, match="the first must find objects"):
        build(second, folder, "1", OWNER, tmp_path, tmp_path / "models", (manifest, artifact))
    record = json.loads((folder / "artifact.json").read_text())
    write_record(folder, {**record, "sdk": "12.0"})
    with pytest.raises(PackageError, match=r"different sdks: 11\.0 and 12\.0"):
        build(manifest, artifact, "1", OWNER, tmp_path, tmp_path / "models", (second, folder))


def test_the_application_for_classes(tmp_path: Path, artifact: Path) -> None:
    manifest = load_manifest(ROOT / "examples" / "mobilenet-v2" / "gemlift.yaml")
    labels = tmp_path / "models" / manifest.name / "names.txt"
    labels.parent.mkdir(parents=True)
    labels.write_text("n01440764 tench, Tinca tinca\nlighthouse\n")
    file = LabelFile(url=labels.as_uri(), sha256=file_sha256(labels), license="MIT")
    section = ClassificationOutput(output="logits", labels=file)
    record = json.loads((artifact / "artifact.json").read_text())
    write_record(artifact, {**record, "model_sha256": manifest.source.sha256})
    manifest = manifest.model_copy(update={"classification": section})
    package = build(manifest, artifact, "1.0.0", OWNER, tmp_path, tmp_path / "models")
    if shutil.which("dpkg-deb") is None:
        pytest.skip("needs dpkg-deb")
    subprocess.run(["dpkg-deb", "--extract", str(package), str(tmp_path / "root")], check=True)
    notice = (tmp_path / "root/usr/share/doc/gemlift-mobilenet-v2/copyright").read_text()
    assert "app.json\nCopyright: the authors of the label file\nLicense: MIT\n" in notice

    found = RUNTIME.split("return [numpy.array(")[0] + "return [numpy.array([[0.0, 2.0]])]\n    def get_TI"
    (tmp_path / "onnxruntime.py").write_text(found + RUNTIME.split("    def get_TI")[1])
    Image.new("RGB", (64, 64)).save(tmp_path / "photo.png")
    base = tmp_path / "root/usr/lib/gemlift-mobilenet-v2"
    command = [sys.executable, "-B", str(base / "start.py"), "--package", str(base), "photo.png"]
    environment = {**os.environ, "PYTHONPATH": str(tmp_path)}
    done = subprocess.run(command, cwd=tmp_path, env=environment, capture_output=True, text=True)
    text = "photo.png: lighthouse 0.88, tench 0.12\nwritten: classes/classes.json\n"
    assert done.stdout == f"ran on: emulation\n{text}", done.stderr
    result = json.loads((tmp_path / "classes" / "classes.json").read_text())
    assert result["images"][0]["classes"][0] == {"class": "lighthouse", "label": 1, "probability": 0.8808}

    (tmp_path / "cv2.py").write_text(CV2)
    watch = [*command[:-1], "street.mp4", "--top", "1"]
    done = subprocess.run(watch, cwd=tmp_path, env=environment, capture_output=True, text=True)
    assert re.search(r"\n6 frames, .*\nwritten: classes/classes.jsonl\n", done.stdout), done.stderr
    entry = json.loads((tmp_path / "classes" / "classes.jsonl").read_text().splitlines()[6])
    assert entry == {"frame": 5, "seconds": 2.5, "classes": result["images"][0]["classes"][:1]}

    (base / "app.json").write_text('{"logits": true, "classes": ["a", "b", "c"]}')
    done = subprocess.run(command, cwd=tmp_path, env=environment, capture_output=True, text=True)
    assert (done.returncode, "3 names, the model gives 2 scores" in done.stderr) == (1, True)


def test_the_application_for_regions(tmp_path: Path, artifact: Path) -> None:
    manifest = load_manifest(ROOT / "examples" / "deeplabv3plus-mobilenetv2" / "gemlift.yaml")
    record = json.loads((artifact / "artifact.json").read_text())
    record |= {part: getattr(manifest, part).model_dump(mode="json") for part in ("input", "preprocessing")}
    write_record(artifact, {**record, "name": manifest.name, "model_sha256": manifest.source.sha256})
    package = build(manifest, artifact, "1.0.0", OWNER, tmp_path, MODELS)
    if shutil.which("dpkg-deb") is None:
        pytest.skip("needs dpkg-deb")
    subprocess.run(["dpkg-deb", "--extract", str(package), str(tmp_path / "root")], check=True)
    (tmp_path / "runtime").mkdir()
    half = "numpy.repeat([[[[15, 0]]]], 256, axis=3).repeat(512, axis=2)"  # a person fills the left half
    runtime = re.sub(r"\[numpy\.array.*\]", f"[{half}]", RUNTIME)
    (tmp_path / "runtime" / "onnxruntime.py").write_text(runtime)
    (tmp_path / "runtime" / "cv2.py").write_text(CV2)
    Image.new("RGB", (832, 416)).save(tmp_path / "street.png")
    base = tmp_path / "root/usr/lib/gemlift-deeplabv3plus-mobilenetv2"
    command = [sys.executable, "-B", str(base / "start.py"), "--package", str(base), "--out", "result"]
    environment = {**os.environ, "PYTHONPATH": str(tmp_path / "runtime")}

    def start(*arguments: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([*command, *arguments], cwd=tmp_path, env=environment, capture_output=True, text=True)

    done = start("street.png", "--draw", "--maps")
    assert "\nstreet.png: person 50.0%\n" in done.stdout, done.stderr
    result = json.loads((tmp_path / "result" / "segments.json").read_text())
    assert result["images"] == [{"file": "street.png", "shares": {"person": 0.5}}]
    classes = Image.open(tmp_path / "result" / "street.map.png")
    assert (classes.size, classes.getpixel((415, 0)), classes.getpixel((416, 0))) == ((832, 416), 15, 0)
    assert (tmp_path / "result" / "street.classes.png").is_file()
    done = start("street.mp4")
    assert "\n6 frames, " in done.stdout, done.stderr
    entry = json.loads((tmp_path / "result" / "segments.jsonl").read_text().splitlines()[6])
    assert entry == {"frame": 5, "seconds": 2.5, "shares": {"person": 0.5}}
    assert "are for images" in start("street.mp4", "--draw").stderr


def test_the_application_for_depth(tmp_path: Path, artifact: Path) -> None:
    manifest = load_manifest(ROOT / "examples" / "midas-small" / "gemlift.yaml")
    record = json.loads((artifact / "artifact.json").read_text())
    record |= {part: getattr(manifest, part).model_dump(mode="json") for part in ("input", "preprocessing")}
    write_record(artifact, {**record, "name": manifest.name, "model_sha256": manifest.source.sha256})
    package = build(manifest, artifact, "1.0.0", OWNER, tmp_path, MODELS)
    if shutil.which("dpkg-deb") is None:
        pytest.skip("needs dpkg-deb")
    subprocess.run(["dpkg-deb", "--extract", str(package), str(tmp_path / "root")], check=True)
    (tmp_path / "runtime").mkdir()
    left = "numpy.repeat([[[4.0, 1.0]]], 128, axis=2).repeat(256, axis=1)"  # the left half is nearer
    runtime = re.sub(r"\[numpy\.array.*\]", f"[{left}]", RUNTIME)
    (tmp_path / "runtime" / "onnxruntime.py").write_text(runtime)
    (tmp_path / "runtime" / "cv2.py").write_text(CV2)
    Image.new("RGB", (832, 416)).save(tmp_path / "street.png")
    base = tmp_path / "root/usr/lib/gemlift-midas-small"
    command = [sys.executable, "-B", str(base / "start.py"), "--package", str(base), "--out", "result"]
    environment = {**os.environ, "PYTHONPATH": str(tmp_path / "runtime")}

    def start(*arguments: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([*command, *arguments], cwd=tmp_path, env=environment, capture_output=True, text=True)

    done = start("street.png", "--draw", "--maps")
    assert "\nstreet.png: nearest " in done.stdout, done.stderr
    near = json.loads((tmp_path / "result" / "depth.json").read_text())["images"][0]["near"]
    assert [row[0] for row in near] == [1, 1, 1]
    assert [row[2] for row in near] == [0, 0, 0]
    gray = Image.open(tmp_path / "result" / "street.near.png")
    assert (gray.size, gray.getpixel((415, 0)), gray.getpixel((416, 0))) == ((832, 416), 255, 0)
    assert (tmp_path / "result" / "street.depth.png").is_file()
    done = start("street.mp4")
    assert "\n6 frames, " in done.stdout, done.stderr
    entry = json.loads((tmp_path / "result" / "depth.jsonl").read_text().splitlines()[6])
    assert (entry["frame"], entry["seconds"]) == (5, 2.5)
    assert [row[::2] for row in entry["near"]] == [[1, 0]] * 3
    assert "are for images" in start("street.mp4", "--draw").stderr


def test_the_application_for_odd_ones(tmp_path: Path, artifact: Path) -> None:
    manifest = load_manifest(ROOT / "examples" / "mobilenet-v2-odd" / "gemlift.yaml")
    record = json.loads((artifact / "artifact.json").read_text())
    record |= {part: getattr(manifest, part).model_dump(mode="json") for part in ("input", "preprocessing")}
    write_record(artifact, {**record, "name": manifest.name, "model_sha256": manifest.source.sha256})
    package = build(manifest, artifact, "1.0.0", OWNER, tmp_path, MODELS)
    if shutil.which("dpkg-deb") is None:
        pytest.skip("needs dpkg-deb")
    subprocess.run(["dpkg-deb", "--extract", str(package), str(tmp_path / "root")], check=True)
    runtime = re.sub(r"\[numpy\.array.*\]", '[inputs["input"][:, :, ::32, ::32]]', RUNTIME)
    (tmp_path / "onnxruntime.py").write_text(runtime)
    for folder, shades in (("good", range(100, 112)), ("new", (105, 200))):
        (tmp_path / folder).mkdir()
        for shade in shades:
            Image.new("RGB", (64, 64), (shade, shade, shade)).save(tmp_path / folder / f"{shade}.png")
    base = tmp_path / "root/usr/lib/gemlift-mobilenet-v2-odd"
    command = [sys.executable, "-B", str(base / "start.py"), "--package", str(base)]
    environment = {**os.environ, "PYTHONPATH": str(tmp_path)}

    def start(*arguments: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([*command, *arguments], cwd=tmp_path, env=environment, capture_output=True, text=True)

    done = start("good", "--learn", "--out", "known")
    assert "\nlearned from 12 photos: known/good.npz\nwritten: known/odd.json\n" in done.stdout, done.stderr
    Image.open(tmp_path / "new" / "105.png").save(tmp_path / "new" / "spot.png")
    with Image.open(tmp_path / "new" / "spot.png") as spot:
        spot.paste((250, 0, 0), (0, 32, 16, 48))
        spot.save(tmp_path / "new" / "spot.png")
    done = start("new", "--good", "known/good.npz", "--draw")
    lines = [" ".join(line.split()[:2]) for line in done.stdout.splitlines()]
    assert lines[-4:-1] == ["105.png: good", "200.png: odd", "spot.png: odd"], done.stdout + done.stderr
    images = json.loads((tmp_path / "odd" / "odd.json").read_text())["images"]
    assert [(entry["file"], entry["odd"]) for entry in images] == [
        ("105.png", False),
        ("200.png", True),
        ("spot.png", True),
    ]
    x1, y1, x2, y2 = images[2]["place"]
    assert (x1 <= 0 < 16 <= x2, y1 <= 32 < 48 <= y2, "place" in images[0]) == (True, True, False)
    marked = Image.open(tmp_path / "odd" / "spot.odd.png")
    assert (marked.size, marked.getpixel((x1, y1))) == ((64, 64), (255, 64, 0))
    (tmp_path / "cv2.py").write_text(CV2)
    done = start("street.mp4", "--good", "known/good.npz")
    assert "\n6 frames, " in done.stdout, done.stderr
    entry = json.loads((tmp_path / "odd" / "odd.jsonl").read_text().splitlines()[6])
    assert (entry["frame"], entry["odd"], entry["oddness"] > 1) == (5, True, True)
    assert "needs folders of photos" in start("street.mp4", "--learn").stderr
    assert "\n6 frames, " in start("street.mp4", "--good", "known/good.npz", "--keep", "0.0003").stdout
    parts = [(tmp_path / "odd" / f"{start}odd.jsonl").read_text().splitlines() for start in ("older-", "")]
    assert [json.loads(part[0])["model"] for part in parts] == ["mobilenet-v2-odd"] * 2
    assert (json.loads(parts[1][-1])["frame"], len(parts[0]) + len(parts[1])) == (5, 2 + 6)
    for name, shades in (("dark", (20, 25, 30, 35)), ("light", (200, 205, 210, 215))):
        (tmp_path / "kinds" / name).mkdir(parents=True)
        for shade in shades:
            Image.new("RGB", (64, 64), (shade, shade, shade)).save(tmp_path / "kinds" / name / f"{shade}.png")
    done = start("kinds", "--learn-classes", "--out", "known")
    text = "\n215.png: light\ntold right by the other photos: 8 of 8; learned: known/classes.npz\n"
    assert text in done.stdout, done.stderr
    done = start("new", "--classes", "known/classes.npz")
    assert "\n105.png: unknown (nearest: " in done.stdout, done.stderr
    images = json.loads((tmp_path / "odd" / "odd.json").read_text())["images"]
    assert [entry["class"] for entry in images[:2]] == [None, "light"]
    assert "not a file written by --learn-classes" in start("new", "--classes", "known/good.npz").stderr
    assert "one folder of photos per class" in start("good", "--learn-classes").stderr
    assert "at least 10 good photos, got 3" in start("new", "--learn").stderr
    assert "one of the arguments --learn --good --learn-classes --classes is required" in start("new").stderr


def test_refusals(tmp_path: Path, manifest: ModelManifest, artifact: Path) -> None:
    for version, owner, message in (
        ("v1", OWNER, "version"),
        ("1.0\nX: y", OWNER, "version"),
        ("1", "ada", "maintain"),
    ):
        with pytest.raises(PackageError, match=message):
            build(manifest, artifact, version, owner, tmp_path, MODELS)
    with pytest.raises(PackageError, match="needs one of the sections"):
        build(manifest.model_copy(update={"detection": None}), artifact, "1", OWNER, tmp_path, MODELS)
    assert next_minor("11.0") == "11.1~"


VIDEO = """
export DEBIAN_FRONTEND=noninteractive  # its tzdata asks questions
apt-get install -y -qq --no-install-recommends python3-opencv > /tmp/apt.log 2>&1 || { cat /tmp/apt.log; exit 1; }
python3 -c '
import cv2, glob
picture = cv2.imread(glob.glob("images/*")[0])
video = cv2.VideoWriter("street.avi", cv2.VideoWriter_fourcc(*"MJPG"), 5, picture.shape[1::-1])
for _ in range(3): video.write(picture)
video.release()'
PACKAGE street.avi MORE --out result
"""
CLEAN = """
set -e
apt-get update -qq > /dev/null
apt-get install -y -qq --no-install-recommends /work/edgeai.deb /work/gemlift-*.deb > /tmp/apt.log 2>&1 ||
  { cat /tmp/apt.log; exit 1; }
cd /work && PACKAGE images --out result
VIDEO
chmod -R a+rwX /work/result
apt-get purge -y -qq PACKAGE > /dev/null 2>&1
find / -xdev \\( -path /proc -o -path /work -o -path /sys \\) -prune -o -name '*gemlift*' -print > /tmp/left
if [ -s /tmp/left ]; then cat /tmp/left; exit 1; fi
echo REMOVED
"""


SECOND = "mobilenet-v2"


def newest(manifest: ModelManifest) -> Path | None:
    """The example as compiled last on this computer."""
    records = list((ROOT / "artifacts" / manifest.name).glob("*/artifact.json"))
    return max(records, key=lambda path: path.stat().st_mtime).parent if records else None


@pytest.mark.slow
@pytest.mark.parametrize(
    "name",
    [
        "yolox-nano-lite",
        "yolox-pose-tiny-lite",
        "deeplabv3plus-mobilenetv2",
        "mobilenet-v2",
        "yolox-nano-lite-mobilenet-v2",
        "mobilenet-v2-odd",
        "midas-small",
    ],
)
def test_install_on_clean_ubuntu(tmp_path: Path, name: str) -> None:
    """apt install, use, apt remove in ubuntu:22.04, with the vendor's PC runtime in host emulation."""
    manifest = load_manifest(ROOT / "examples" / name.removesuffix(f"-{SECOND}") / "gemlift.yaml")
    second = load_manifest(ROOT / "examples" / SECOND / "gemlift.yaml") if name.endswith(f"-{SECOND}") else None
    compiled, then = newest(manifest), newest(second) if second else None
    vendor = ROOT / "vendor"
    images = sorted((ROOT / "models" / "datasets" / "coco-val2017-calibration").glob("*.jpg"))
    if not compiled or not images or not (vendor / "tidl").is_dir():
        pytest.skip("needs 'vendor fetch', 'model fetch' and 'compile' of the examples")
    build(manifest, compiled, "1.0.0", OWNER, tmp_path, MODELS, (second, then) if second and then else None)
    environment = (
        "export PYTHONPATH=/vendor/site TIDL_TOOLS_PATH=/vendor/tidl_tools LD_LIBRARY_PATH=/vendor/tidl_tools\n"
    )
    control = f"Package: t3-gem-o1-edgeai\nVersion: 11.0-3~ubuntu22.04\nArchitecture: all\nMaintainer: {OWNER}\n"
    members = {"debian-binary": b"2.0\n", "control.tar.gz": _tar({"control": f"{control}Description: test\n".encode()})}
    (tmp_path / "edgeai.deb").write_bytes(
        _ar({**members, "data.tar.gz": _tar({"opt/t3-edgeai-env": environment.encode()})})
    )
    (tmp_path / "images").mkdir()
    for image in images[: 12 if manifest.anomaly else 1]:
        shutil.copy(image, tmp_path / "images")
    unpacked = toolchain.unpack(toolchain.vendor_set(), vendor)
    clean = CLEAN
    if manifest.anomaly:
        clean = clean.replace("images --out", "images --learn --out")
        clean = clean.replace("VIDEO", "PACKAGE images --good result/good.npz --out result\nVIDEO")
    clean = clean.replace("VIDEO", VIDEO).replace("PACKAGE", f"gemlift-{name}")
    more = {"detection": "--tiles 2x1 --count all=0,0,1,0,1,1,0,1", "anomaly": "--good result/good.npz"}
    clean = clean.replace("MORE", more.get(manifest.task, ""))
    command = ["docker", "run", "--rm", "--network", "host", "--shm-size", "2g", "-v", f"{tmp_path}:/work"]
    command += ["-v", f"{unpacked}:/vendor:ro", "-e", "http_proxy", "-e", "https_proxy"]
    done = subprocess.run(
        [*command, "ubuntu:22.04", "bash", "-c", clean],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    assert done.stdout.startswith("ran on: emulation\n")
    assert done.stdout.endswith("REMOVED\n")
    assert ("\nthen mobilenet-v2, ran on: emulation\n" in done.stdout) == bool(second)
    file, field = {
        "detection": ("detections.json", "objects"),
        "keypoint": ("detections.json", "objects"),
        "segmentation": ("segments.json", "shares"),
        "classification": ("classes.json", "classes"),
        "anomaly": ("odd.json", "oddness"),
        "depth": ("depth.json", "near"),
    }[manifest.task]
    assert "\n3 frames, " in done.stdout
    assert len((tmp_path / "result" / f"{file}l").read_text().splitlines()) == 4
    assert json.loads((tmp_path / "result" / file).read_text())["images"][0][field]
