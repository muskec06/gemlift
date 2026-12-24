# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Count tracked objects that cross a line or are in a zone. An object is where the middle of its lower edge is."""

from collections import Counter
from collections.abc import Sequence
from typing import Any, NamedTuple

from gemlift.apps.track import Tracked

SURE_SHARE = 0.1
"""An object is on one side of a line when it is this share of its height away: standing on the line counts nothing."""

Point = tuple[float, float]


class Area(NamedTuple):
    """Two points: a line. More: the corners of a zone. In shares of the image, 0 to 1."""

    name: str
    points: "tuple[Point, ...]"


def parse_area(text: str) -> Area:
    """door=0.5,0,0.5,1"""
    name, _, numbers = text.partition("=")
    try:
        values = [float(number) for number in numbers.split(",")]
    except ValueError:
        values = []
    points = tuple(zip(values[::2], values[1::2], strict=False))
    if not name or len(values) < 4 or len(values) % 2 or not all(0 <= value <= 1 for value in values):
        raise ValueError(f"'{text}' is not NAME=x,y,x,y (a line) or with more points (a zone), each from 0 to 1")
    if len(set(points)) != len(points):
        raise ValueError(f"'{text}': two points are the same")
    return Area(name, points)


class Counts:
    def __init__(self, areas: "Sequence[Area]") -> None:
        if len({area.name for area in areas}) != len(areas):
            raise ValueError("two lines or zones have the same name")
        self._areas = list(areas)
        self._totals: dict[str, dict[str, Counter[str]]] = {}
        for area in areas:
            ways = ("entered", "now") if len(area.points) > 2 else directions(area)
            self._totals[area.name] = {way: Counter() for way in ways}
        self._before: dict[tuple[str, int], tuple[int, Point]] = {}
        """Line and object: its last sure side, and where it was then."""
        self._entered: set[tuple[str, int]] = set()

    def update(
        self, objects: "Sequence[Tracked]", names: "Sequence[str]", size: "tuple[int, int]", alive: "set[int]"
    ) -> "list[dict[str, Any]]":
        """What happened in this frame. `names`: the class of each object. `alive`: numbers that may come back."""
        events: list[dict[str, Any]] = []
        for area in self._areas:
            corners = [(x * size[0], y * size[1]) for x, y in area.points]
            totals = self._totals[area.name]
            if len(corners) > 2:
                totals["now"].clear()
            for tracked, name in zip(objects, names, strict=True):
                box, key = tracked.item.box, (area.name, tracked.number)
                place = (box.x1 + box.x2) / 2, box.y2
                if len(corners) > 2:
                    way = self._in_zone(key, place, corners, name)
                else:
                    way = self._over_line(key, place, corners, SURE_SHARE * (box.y2 - box.y1), directions(area))
                if way is not None:
                    totals[way][name] += 1
                    events.append({"area": area.name, "event": way, "class": name, "id": tracked.number})
        self._before = {key: value for key, value in self._before.items() if key[1] in alive}
        self._entered = {key for key in self._entered if key[1] in alive}
        return events

    def totals(self) -> "dict[str, dict[str, dict[str, int]]]":
        return {
            area: {way: dict(sorted(count.items())) for way, count in ways.items()}
            for area, ways in self._totals.items()
        }

    def _in_zone(self, key: "tuple[str, int]", place: Point, corners: "list[Point]", name: str) -> "str | None":
        if not _inside(place, corners):
            return None
        self._totals[key[0]]["now"][name] += 1
        if key in self._entered:
            return None
        self._entered.add(key)
        return "entered"

    def _over_line(
        self, key: "tuple[str, int]", place: Point, ends: "list[Point]", sure: float, ways: "tuple[str, str]"
    ) -> "str | None":
        away = _distance(place, ends[0], ends[1])
        if abs(away) < sure:
            return None
        side = 1 if away > 0 else -1
        old = self._before.get(key)
        self._before[key] = side, place
        if old is None or old[0] == side:
            return None
        # Between the ends, not past them: they lie on different sides of the object's way.
        if _distance(ends[0], old[1], place) * _distance(ends[1], old[1], place) > 0:
            return None
        return ways[side > 0]


def directions(line: Area) -> "tuple[str, str]":
    """Ways over the line as seen in the image, whichever end was given first."""
    (x1, y1), (x2, y2) = line.points
    return ("left", "right") if abs(y2 - y1) >= abs(x2 - x1) else ("up", "down")


def _distance(place: Point, a: Point, b: Point) -> float:
    """From the line through a and b, positive right of a steep line and below a flat one."""
    x, y = b[0] - a[0], b[1] - a[1]
    if (abs(y) >= abs(x) and y < 0) or (abs(y) < abs(x) and x > 0):
        x, y = -x, -y
    length = (x * x + y * y) ** 0.5
    return ((place[0] - a[0]) * y - (place[1] - a[1]) * x) / length if length else 0.0


def _inside(place: Point, corners: "list[Point]") -> bool:
    x, y = place
    inside = False
    for (x1, y1), (x2, y2) in zip(corners, [*corners[1:], corners[0]], strict=True):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside
