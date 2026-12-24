# SPDX-License-Identifier: Apache-2.0 AND MIT
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Method and its values: from gemscout, Copyright (c) 2026 gemscout, MIT License, see LICENSE.gemscout.
"""Give each object of a video a number that it keeps from frame to frame. Needs only numpy.

As ByteTrack does it: a Kalman filter guesses where each object is now. Sure
boxes are matched first; weak ones may only carry on an object already known,
so a half hidden one keeps its number.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple

import numpy as np

from gemlift.boxes import Box, Found, overlaps

WEAK_SCORE = 0.1
SURE_IOU, WEAK_IOU = 0.2, 0.5
FORGET_AFTER = 30
"""Frames an object may be out of sight."""
POSITION, SPEED = 1 / 20, 1 / 160
"""Uncertainty as shares of the box height."""


class Tracked(NamedTuple):
    item: Found
    number: int


@dataclass
class _Track:
    number: int
    label: int
    state: Any
    """Center x, center y, width / height, height, and the change of each per frame."""
    spread: Any
    """[3, 4]: variance of the value, of value and change together, of the change; per state value."""
    known: bool
    """False until seen twice: a single box may be a mistake."""
    missed: int = 0


class Tracker:
    def __init__(self, sure_score: float) -> None:
        """`sure_score`: from here on a box can start a new object."""
        self._sure = sure_score
        self._tracks: list[_Track] = []
        self._next = 1
        self._first = True

    def numbers(self) -> set[int]:
        """Objects not yet forgotten."""
        return {track.number for track in self._tracks}

    def update(self, found: Sequence[Found]) -> list[Tracked]:
        """The boxes of the next frame that belong to a known object."""
        for track in self._tracks:
            _move(track)
        sure = [item for item in found if item.score >= self._sure]
        weak = [item for item in found if WEAK_SCORE <= item.score < self._sure]
        known, new = ([track for track in self._tracks if track.known is state] for state in (True, False))
        seen: list[tuple[_Track, Found]] = []
        known, sure = _match(known, sure, SURE_IOU, seen)
        _match(known, weak, WEAK_IOU, seen)
        _, sure = _match(new, sure, SURE_IOU, seen)
        for track, item in seen:
            _correct(track, _measured(item.box))
            track.known, track.missed = True, 0
        for item in sure:
            track = self._start(item)
            seen.append((track, item))
        self._first = False
        self._tracks = [t for t in self._tracks if t.missed == 0 or (t.known and t.missed <= FORGET_AFTER)]
        return sorted((Tracked(item, t.number) for t, item in seen if t.known), key=lambda tracked: tracked.number)

    def _start(self, item: Found) -> _Track:
        height = item.box.y2 - item.box.y1
        value = np.array([2 * POSITION * height, 2 * POSITION * height, 1e-2, 2 * POSITION * height])
        change = np.array([10 * SPEED * height, 10 * SPEED * height, 1e-5, 10 * SPEED * height])
        track = _Track(
            number=self._next,
            label=item.box.label,
            state=np.concatenate([_measured(item.box), np.zeros(4)]),
            spread=np.stack([value**2, np.zeros(4), change**2]),
            known=self._first,
        )
        self._next += 1
        self._tracks.append(track)
        return track


def _match(
    tracks: "list[_Track]", items: "list[Found]", least: float, seen: "list[tuple[_Track, Found]]"
) -> "tuple[list[_Track], list[Found]]":
    """Append the pairs of the same class to `seen`, best overlap first; returns what is left over."""
    if not tracks or not items:
        return tracks, items
    iou = overlaps([_box(track) for track in tracks], [item.box for item in items], [False] * len(items))
    iou *= np.array([track.label for track in tracks])[:, None] == np.array([item.box.label for item in items])
    pairs: list[list[int]] = np.argwhere(iou >= least).tolist()
    pairs.sort(key=lambda pair: -float(iou[pair[0], pair[1]]))
    rows: set[int] = set()
    columns: set[int] = set()
    for row, column in pairs:
        if row not in rows and column not in columns:
            rows.add(row)
            columns.add(column)
            seen.append((tracks[row], items[column]))
    return (
        [track for index, track in enumerate(tracks) if index not in rows],
        [item for index, item in enumerate(items) if index not in columns],
    )


def _measured(box: Box) -> Any:
    width, height = box.x2 - box.x1, max(box.y2 - box.y1, 1e-6)
    return np.array([box.x1 + width / 2, box.y1 + height / 2, width / height, height])


def _box(track: _Track) -> Box:
    x, y, ratio, height = track.state[:4].tolist()
    half = ratio * height / 2
    return Box(x - half, y - height / 2, x + half, y + height / 2, track.label)


def _noise(share: float, ratio: float, height: float) -> Any:
    return np.array([share * height, share * height, ratio, share * height]) ** 2


# The four values do not influence each other, so no 8 x 8 matrices are needed.


def _move(track: _Track) -> None:
    height = float(track.state[3])
    track.state[:4] += track.state[4:]
    track.spread[0] += 2 * track.spread[1] + track.spread[2] + _noise(POSITION, 1e-2, height)
    track.spread[1] += track.spread[2]
    track.spread[2] += _noise(SPEED, 1e-5, height)
    track.missed += 1


def _correct(track: _Track, measured: Any) -> None:
    total = track.spread[0] + _noise(POSITION, 1e-1, float(track.state[3]))
    value, change = track.spread[0] / total, track.spread[1] / total
    off = measured - track.state[:4]
    track.state[:4] += value * off
    track.state[4:] += change * off
    track.spread[2] -= change * track.spread[1]
    track.spread[1] *= 1 - value
    track.spread[0] *= 1 - value
