# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path
from typing import Any

import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper

from gemlift import oddness
from gemlift.accuracy import LabelError
from gemlift.model.graph import GraphError, read_graph, with_outputs
from gemlift.model.manifest import load_manifest
from gemlift.tasks import Labelled, task_of

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "mobilenet-v2-odd" / "gemlift.yaml"


def photos(count: int, seed: int, shift: float = 0) -> list[list[Any]]:
    """Feature maps of 6 channels; the first two vary together, `shift` apart."""
    numbers = np.random.default_rng(seed)
    maps: list[list[Any]] = []
    for _ in range(count):
        level = numbers.normal(size=(1, 6, 1, 1))
        level[0, 1] = level[0, 0] + shift
        maps.append([(level + 0.01 * numbers.normal(size=(1, 6, 4, 4))).astype("float32")])
    return maps


def rows(maps: list[list[Any]]) -> list[Any]:
    return [oddness.describe(outputs) for outputs in maps]


def test_odd_ones_are_beyond_the_limit(tmp_path: Path) -> None:
    good, own = oddness.learn(rows(photos(60, 1)), false_alarms=0.1)
    assert sum(value > 1 for value in own) == 6
    good.save(tmp_path / "good.npz", "key")
    known = oddness.load(tmp_path / "good.npz", "key")
    fine = [known.oddness(row) for row in rows(photos(100, 2))]
    odd = [known.oddness(row) for row in rows(photos(100, 3, shift=4))]
    assert sum(value > 1 for value in fine) < 25
    assert min(odd) > 1
    assert [good.oddness(row) for row in rows(photos(3, 4))] == [known.oddness(row) for row in rows(photos(3, 4))]


def test_where_it_is_odd(tmp_path: Path) -> None:
    good, _ = oddness.learn(rows(photos(30, 1)), 0.1)
    (maps,) = photos(1, 2)[0]
    fine = good.oddness(oddness.describe([maps]))
    maps[0, :, 1, 3] += 0.8
    seen = oddness.describe([maps])
    assert good.oddness(seen) > fine
    assert good.oddest_place(seen) == (0.5, 0, 1, 0.75)
    larger = oddness.describe([maps, np.repeat(np.repeat(maps, 2, 2), 2, 3)])
    assert larger.places.shape == (4, 4, 12)
    assert np.allclose(larger.places[:, :, :6], larger.places[:, :, 6:])


def test_what_does_not_fit(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="at least 10 good photos, got 9"):
        oddness.learn(rows(photos(9, 1)), 0.1)
    with pytest.raises(ValueError, match="expected feature maps"):
        oddness.describe([np.zeros((2, 3, 4, 4))])
    good, _ = oddness.learn(rows(photos(10, 1)), 0.1)
    good.save(tmp_path / "good.npz", "one")
    with pytest.raises(ValueError, match="another compiled model"):
        oddness.load(tmp_path / "good.npz", "two")
    np.savez(tmp_path / "other.npz", x=np.zeros(3))
    with pytest.raises(ValueError, match="not a file written by --learn"):
        oddness.load(tmp_path / "other.npz", "one")
    (tmp_path / "text.npz").write_text("hello")
    with pytest.raises(ValueError, match="not a file written by --learn"):
        oddness.load(tmp_path / "text.npz", "one")
    alike = [oddness.describe([np.ones((1, 4))])] * 12  # the same photo again and again
    same, _ = oddness.learn(alike, 0.1)
    assert same.oddness(alike[0]) <= 1 < same.oddness(oddness.describe([np.full((1, 4), 1.1)]))
    assert same.oddest_place(alike[0]) is None  # a model without maps
    with pytest.raises(ValueError, match="must be a multiple"):
        oddness.describe([np.zeros((1, 3, 6, 6)), np.zeros((1, 3, 4, 4))])


def test_accuracy(tmp_path: Path) -> None:
    manifest = load_manifest(EXAMPLE)
    task = task_of(manifest)
    images = [tmp_path / "good" / f"{index:02}.png" for index in range(60)]
    images += [tmp_path / "scratch" / f"{index}.png" for index in range(5)]
    truth = task.read_labels(manifest, tmp_path, images, tmp_path)
    maps = photos(60, 1) + photos(5, 2, shift=4)
    result = task.score(Labelled({}, manifest, images, truth), ([outputs] for outputs in maps))
    assert list(result) == ["auroc", "odd_found", "false_alarms"]
    assert (result["auroc"], result["odd_found"]) == (1, 1)
    assert result["false_alarms"] < 0.4
    for some in (images[:60], images[41:]):
        with pytest.raises(LabelError, match="needs 20 images in 'good'"):
            task.read_labels(manifest, tmp_path, some, tmp_path)
    with pytest.raises(ValueError, match="use 'accuracy' or the package"):
        task.class_names(manifest, tmp_path)


def test_a_model_cut_at_its_features(tmp_path: Path) -> None:
    def tensor(name: str) -> onnx.ValueInfoProto:
        return helper.make_tensor_value_info(name, TensorProto.FLOAT, [1, 2])

    weights = [helper.make_tensor(name, TensorProto.FLOAT, [1, 2], [1, 2]) for name in ("w1", "w2")]
    nodes = [
        helper.make_node("Add", ["x", "w1"], ["a"], "first"),
        helper.make_node("Relu", ["a"], ["b"], "side"),
        helper.make_node("Add", ["a", "w2"], ["c"], "last"),
    ]
    graph = helper.make_graph(nodes, "g", [tensor("x"), tensor("w1"), tensor("w2")], [tensor("c")], weights)
    source, target = tmp_path / "model.onnx", tmp_path / "cut.onnx"
    onnx.save(helper.make_model(graph), str(source))
    target.write_bytes(with_outputs(source, ("b", "a")))
    cut = onnx.load(str(target)).graph
    assert [node.name for node in cut.node] == ["first", "side"]
    assert [output.name for output in cut.output] == ["b", "a"]
    assert [item.name for item in (*cut.input, *cut.initializer)] == ["x", "w1", "w1"]
    assert len(read_graph(target).nodes) == 2
    for name in ("d", "x"):
        with pytest.raises(GraphError, match=f"no tensor called {name}"):
            with_outputs(source, (name,))
