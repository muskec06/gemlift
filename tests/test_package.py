# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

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
        self.prefix, self.runs = settings.profile_file_prefix, 0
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

    (base / "model" / "model.onnx").write_bytes(b"changed")
    done = start("street.png")
    assert (done.returncode, done.stdout) == (1, "")
    assert "model.onnx changed" in done.stderr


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
    text = "photo.png: lighthouse 0.88; tench, Tinca tinca 0.12\nwritten: classes/classes.json\n"
    assert done.stdout == f"ran on: emulation\n{text}", done.stderr
    result = json.loads((tmp_path / "classes" / "classes.json").read_text())
    assert result["images"][0]["classes"][0] == {"class": "lighthouse", "label": 1, "probability": 0.8808}

    (base / "app.json").write_text('{"logits": true, "classes": ["a", "b", "c"]}')
    done = subprocess.run(command, cwd=tmp_path, env=environment, capture_output=True, text=True)
    assert (done.returncode, "3 names, the model gives 2 scores" in done.stderr) == (1, True)


def test_refusals(tmp_path: Path, manifest: ModelManifest, artifact: Path) -> None:
    for version, owner, message in (
        ("v1", OWNER, "version"),
        ("1.0\nX: y", OWNER, "version"),
        ("1", "ada", "maintain"),
    ):
        with pytest.raises(PackageError, match=message):
            build(manifest, artifact, version, owner, tmp_path, MODELS)
    with pytest.raises(PackageError, match="needs the section"):
        build(manifest.model_copy(update={"detection": None}), artifact, "1", OWNER, tmp_path, MODELS)
    assert next_minor("11.0") == "11.1~"


CLEAN = """
set -e
apt-get update -qq > /dev/null
apt-get install -y -qq --no-install-recommends /work/edgeai.deb /work/gemlift-*.deb > /tmp/apt.log 2>&1 ||
  { cat /tmp/apt.log; exit 1; }
cd /work && PACKAGE images --out result
chmod -R a+rwX /work/result
apt-get purge -y -qq PACKAGE > /dev/null 2>&1
find / -xdev \\( -path /proc -o -path /work -o -path /sys \\) -prune -o -name '*gemlift*' -print > /tmp/left
if [ -s /tmp/left ]; then cat /tmp/left; exit 1; fi
echo REMOVED
"""


@pytest.mark.slow
@pytest.mark.parametrize("name", ["yolox-nano-lite", "mobilenet-v2"])
def test_install_on_clean_ubuntu(tmp_path: Path, name: str) -> None:
    """apt install, use, apt remove in ubuntu:22.04, with the vendor's PC runtime in host emulation."""
    manifest = load_manifest(ROOT / "examples" / name / "gemlift.yaml")
    compiled = sorted(
        (ROOT / "artifacts" / manifest.name).glob("*/artifact.json"), key=lambda path: path.stat().st_mtime
    )
    vendor = ROOT / "vendor"
    images = sorted((ROOT / "models" / "datasets" / "coco-val2017-calibration").glob("*.jpg"))
    if not compiled or not images or not (vendor / "tidl").is_dir():
        pytest.skip("needs 'vendor fetch', 'model fetch' and 'compile' of the examples")
    build(manifest, compiled[-1].parent, "1.0.0", OWNER, tmp_path, MODELS)
    environment = (
        "export PYTHONPATH=/vendor/site TIDL_TOOLS_PATH=/vendor/tidl_tools LD_LIBRARY_PATH=/vendor/tidl_tools\n"
    )
    control = f"Package: t3-gem-o1-edgeai\nVersion: 11.0-3~ubuntu22.04\nArchitecture: all\nMaintainer: {OWNER}\n"
    members = {"debian-binary": b"2.0\n", "control.tar.gz": _tar({"control": f"{control}Description: test\n".encode()})}
    (tmp_path / "edgeai.deb").write_bytes(
        _ar({**members, "data.tar.gz": _tar({"opt/t3-edgeai-env": environment.encode()})})
    )
    (tmp_path / "images").mkdir()
    shutil.copy(images[0], tmp_path / "images")
    unpacked = toolchain.unpack(toolchain.vendor_set(), vendor)
    command = ["docker", "run", "--rm", "--network", "host", "--shm-size", "2g", "-v", f"{tmp_path}:/work"]
    command += ["-v", f"{unpacked}:/vendor:ro", "-e", "http_proxy", "-e", "https_proxy"]
    done = subprocess.run(
        [*command, "ubuntu:22.04", "bash", "-c", CLEAN.replace("PACKAGE", f"gemlift-{name}")],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    assert done.stdout.startswith("ran on: emulation\n")
    assert done.stdout.endswith("REMOVED\n")
    file, field = ("detections.json", "objects") if manifest.detection else ("classes.json", "classes")
    assert json.loads((tmp_path / "result" / file).read_text())["images"][0][field]
