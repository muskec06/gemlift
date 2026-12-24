# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from collections.abc import Sequence
from typing import Any

import pytest

from gemlift.apps.count import Counts, parse_area
from gemlift.apps.track import FORGET_AFTER, Tracked, Tracker
from gemlift.boxes import Box, Found

SIZE = 1000, 500


def person(x: float, y: float = 300, score: float = 0.8, label: int = 0) -> Found:
    """40 x 100, `x` in its middle, `y` its feet."""
    return Found(Box(x - 20, y - 100, x + 20, y, label), score)


def test_two_people_meet_and_keep_their_numbers() -> None:
    tracker = Tracker(0.5)
    for step in range(60):
        right, left = 200 + 10 * step, 800 - 10 * step
        numbers = {item.number: item.item.box.x1 + 20 for item in tracker.update([person(right), person(left, 330)])}
        assert numbers == {1: pytest.approx(right), 2: pytest.approx(left)}


def test_hidden_and_weak_boxes() -> None:
    tracker = Tracker(0.5)
    for step in range(10):
        tracker.update([person(100 + 8 * step)])
    (weak,) = tracker.update([person(180, score=0.2)])  # half hidden: still the same
    assert weak.number == 1
    for _ in range(8):
        assert tracker.update([]) == []
    (back,) = tracker.update([person(100 + 8 * 19)])
    assert back.number == 1
    for _ in range(FORGET_AFTER + 1):
        tracker.update([])
    assert tracker.numbers() == set()


def test_what_starts_an_object() -> None:
    tracker = Tracker(0.5)
    tracker.update([])
    assert tracker.update([person(100), person(500, score=0.3)]) == []  # new, seen once; weak ones never start
    assert [item.number for item in tracker.update([person(102), person(500, score=0.3)])] == [1]
    assert tracker.update([person(104, label=2)]) == []  # another class is another object


def walk(area: str, places: "Sequence[tuple[float, float]]", number: int = 1) -> "tuple[list[str], dict[str, Any]]":
    counts = Counts([parse_area(area)])
    events: list[str] = []
    for x, y in places:
        tracked = [Tracked(person(x, y), number)]
        events += [event["event"] for event in counts.update(tracked, ["person"], SIZE, {number})]
    return events, counts.totals()


@pytest.mark.parametrize("line", ["door=0.5,0.2,0.5,1", "door=0.5,1,0.5,0.2"])
def test_over_a_line(line: str) -> None:
    way = [(x, 300.0) for x in range(400, 620, 20)]
    assert walk(line, way) == (["right"], {"door": {"left": {}, "right": {"person": 1}}})
    assert walk(line, way + way[::-1])[0] == ["right", "left"]
    # Trembling on the line, and passing beyond its end, count nothing.
    assert walk(line, [(400, 300), (495, 300), (505, 300), (495, 300), (505, 300), (420, 300)])[0] == []
    assert walk(line, [(x, 60.0) for x in range(400, 620, 20)])[0] == []


def test_over_a_flat_line() -> None:
    assert walk("step=0,0.5,1,0.6", [(300, 200), (300, 400)])[0] == ["down"]
    assert walk("step=1,0.6,0,0.5", [(300, 400), (300, 200)])[0] == ["up"]


def test_in_a_zone() -> None:
    zone = "yard=0.4,0.4,0.6,0.4,0.6,0.8,0.4,0.8"
    events, totals = walk(zone, [(300, 300), (450, 300), (500, 300)])
    assert (events, totals) == (["entered"], {"yard": {"entered": {"person": 1}, "now": {"person": 1}}})
    events, totals = walk(zone, [(450, 300), (700, 300), (450, 300), (700, 300)])
    assert (events, totals) == (["entered"], {"yard": {"entered": {"person": 1}, "now": {}}})


@pytest.mark.parametrize(
    "text", ["0,0,1,1", "a=1,1", "a=0,0,1", "a=0,0,1,x", "a=0,0,2,1", "a=0,0,0,0", "a=0,0,nan,1", "=0,0,1,1"]
)
def test_wrong_areas(text: str) -> None:
    with pytest.raises(ValueError, match="'"):
        parse_area(text)
    with pytest.raises(ValueError, match="same name"):
        Counts([parse_area("a=0,0,1,1"), parse_area("a=0,0,1,0")])
