# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from gemlift import cli, tune
from gemlift.agreement import Agreement
from gemlift.backends import CompileResult, ToolchainError
from gemlift.backends.base import DetectionCheck, OutputCheck
from gemlift.cli import app
from gemlift.compile import Compiled
from gemlift.model import ModelManifest
from gemlift.tasks import detection
from gemlift.tune import Trial, choose, judge

ROOT = Path(__file__).resolve().parent.parent


def compiled(*correlations: float | None, detections: DetectionCheck | None = None) -> CompileResult:
    outputs = tuple(OutputCheck(name="y", same_shape=True, correlation=value) for value in correlations)
    return CompileResult(
        nodes=2, offloaded=2, subgraphs=1, cpu_nodes=(), emulated_inputs=1, emulation=outputs, detections=detections
    )


def test_judge() -> None:
    assert judge(compiled(0.9, 0.7)) == (0.7, "lowest correlation 0.7")
    assert judge(compiled(-0.4))[0] == 0.0
    assert judge(compiled(0.9, None))[0] is None
    boxes = DetectionCheck(cpu=6, cpu_found=5, emulated=4, emulated_found=3)
    assert judge(compiled(0.1, detections=boxes)) == (0.8, "5 of 6 CPU boxes kept, 1 extra")


def test_the_fastest_of_equals_wins() -> None:
    def trials(*scores: float | None) -> list[Trial]:
        return [Trial(str(index), {}, score, "") for index, score in enumerate(scores)]

    assert choose(trials(0.5, 0.94, 0.95)) == trials(0.5, 0.94)[1]
    assert choose(trials(None, 0.2)) == trials(None, 0.2)[1]
    assert choose(trials(None, None)) is None


@pytest.mark.parametrize("all_fail", [False, True])
def test_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, all_fail: bool) -> None:
    seen: list[dict[str, Any]] = []

    def compile_manifest(manifest: ModelManifest, *_: Any) -> Compiled:
        options = manifest.compile.options
        seen.append(options)
        if all_fail or not options:
            raise ToolchainError("broken")
        folder = Path("wide" if "tensor_bits" in options else "narrow")
        return Compiled(folder, {"result": compiled(0.9).model_dump()}, reused=False)

    def agreement(folder: Path, images: list[Path], _: Path) -> Agreement:
        return Agreement(len(images), 9 if folder.name == "wide" else 5, 10)

    monkeypatch.setattr(tune, "compile_manifest", compile_manifest)
    monkeypatch.setattr("gemlift.agreement.measure_agreement", agreement)
    monkeypatch.setattr(cli, "_checked_graph", lambda *_: None)
    monkeypatch.setattr(cli, "image_paths", lambda *_: [Path("a.jpg")] * 10)
    result = CliRunner().invoke(app, ["tune", str(ROOT / "examples" / "mobilenet-v2" / "gemlift.yaml")])
    # The manifest's own choice among the settings is not mixed into the others.
    assert seen == [{}, {"advanced_options:quantization_scale_type": 4}, {"tensor_bits": 16}]
    assert "8 bit, one scale per layer: did not compile: broken" in result.output
    if all_fail:
        assert (result.exit_code, "no setting worked" in result.output) == (1, True)
    else:
        assert result.exit_code == 0, result.output
        assert "16 bit: same best class in 9 of 10 images" in result.output
        assert "best: 16 bit\nset in gemlift.yaml, under compile:\n  options:\n    tensor_bits: 16\n" in result.output


def test_detection_is_scored_with_the_labels(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def compile_manifest(manifest: ModelManifest, *_: Any) -> Compiled:
        name = "wide" if "tensor_bits" in manifest.compile.options else "narrow"
        return Compiled(Path(name), {"result": compiled(0.9).model_dump()}, reused=False)

    def score(_: Path, __: Path, ___: Path, folder: Path) -> tuple[float, str]:
        value = 0.45 if folder.name == "wide" else 0.01
        return value, f"mAP@0.5 {value} on 100 images"

    monkeypatch.setattr(tune, "compile_manifest", compile_manifest)
    monkeypatch.setattr(cli, "score_on_pc", score)
    monkeypatch.setattr(detection, "label_file", lambda *_: (Path("x"), None))
    monkeypatch.setattr(detection, "read_coco", lambda *_: None)
    monkeypatch.setattr(cli, "_checked_graph", lambda *_: None)
    monkeypatch.setattr(cli, "image_paths", lambda *_: [])
    result = CliRunner().invoke(app, ["tune", str(ROOT / "examples" / "yolox-nano" / "gemlift.yaml")])
    assert result.exit_code == 0, result.output
    assert "16 bit: mAP@0.5 0.45 on 100 images, 2 of 2 nodes, wide\nbest: 16 bit\n" in result.output
