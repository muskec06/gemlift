# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Compare a measurement report with an earlier one."""

from pathlib import Path
from typing import Literal, NamedTuple

import yaml
from pydantic import Field

from gemlift.report import Report
from gemlift.schema import Strict, load_yaml

# Share of the baseline value. Latency minimum and maximum are single samples and are shown, not judged.
DEFAULT_TOLERANCE = {
    "latency_median": 0.05,
    "latency_p90": 0.10,
    "accelerator_time_median": 0.05,
    "cpu_time_median": 0.15,
    "peak_memory": 0.10,
    "map_50": 0.02,
    "map_50_95": 0.02,
    "top_1": 0.02,
    "top_5": 0.02,
}
HIGHER_IS_BETTER = ("map_50", "map_50_95", "top_1", "top_5")
SAME = ("model", "model_sha256", "board", "ran_on", "input", "user")


class CompareError(Exception):
    """The two reports do not measure the same thing."""


class Baseline(Strict):
    tolerance: dict[str, float] = Field(min_length=1)
    """Metric -> allowed share of worsening. Metrics without one are shown, not judged."""
    report: Report


class Row(NamedTuple):
    metric: str
    unit: str
    before: float
    after: float | None
    status: Literal["ok", "worse", "missing", "info"]


def write_baseline(report: Report, path: Path) -> None:
    measured = {measurement.metric for measurement in report.measurements}
    tolerance = {metric: value for metric, value in DEFAULT_TOLERANCE.items() if metric in measured}
    baseline = Baseline(tolerance=tolerance, report=report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(baseline.model_dump(mode="json"), sort_keys=False), encoding="utf-8")


def load_baseline(path: Path) -> Baseline:
    return load_yaml(path, Baseline)


def load_report(path: Path) -> Report:
    return load_yaml(path, Report)  # JSON is YAML


def compare(new: Report, baseline: Baseline) -> list[Row]:
    """One row per metric of the baseline, in its order."""
    old = baseline.report
    different = [
        f"{name} was {getattr(old, name)}, is {getattr(new, name)}"
        for name in SAME
        if getattr(old, name) != getattr(new, name)
    ]
    if different:
        raise CompareError("not comparable: " + "; ".join(different))
    values = {measurement.metric: measurement for measurement in new.measurements}
    rows: list[Row] = []
    for before in old.measurements:
        allowed = baseline.tolerance.get(before.metric)
        after = values.get(before.metric)
        if after is not None and after.unit != before.unit:
            raise CompareError(f"not comparable: {before.metric} was in {before.unit}, is in {after.unit}")
        if allowed is None:
            status = "info"
        elif after is None:
            status = "missing"
        else:
            change = after.value - before.value
            worsening = -change if before.metric in HIGHER_IS_BETTER else change
            status = "worse" if worsening > allowed * abs(before.value) + 1e-9 else "ok"
        rows.append(Row(before.metric, before.unit, before.value, after.value if after else None, status))
    return rows


def passed(rows: list[Row]) -> bool:
    return all(row.status in ("ok", "info") for row in rows)


def comparison_text(rows: list[Row], new: Report, baseline: Baseline) -> str:
    changes = [
        f"note: {name} changed from {before.get(name) or '?'} to {after.get(name) or '?'}"
        for before, after in [(_context(baseline.report), _context(new))]
        for name in sorted({*before, *after})
        if before.get(name) != after.get(name)
    ]
    lines = [f"{'metric':<26}{'baseline':>12}{'now':>12}{'change':>9}  allowed  result"]
    for row in rows:
        now = "-" if row.after is None else f"{row.after:g}"
        change = "-" if row.after is None or not row.before else f"{(row.after / row.before - 1) * 100:+.1f}%"
        allowed = f"{baseline.tolerance[row.metric] * 100:g}%" if row.metric in baseline.tolerance else "-"
        lines.append(
            f"{f'{row.metric} [{row.unit}]':<26}{row.before:>12g}{now:>12}{change:>9}  {allowed:>7}  {row.status}"
        )
    return "\n".join([*changes, *lines, f"compare: {'OK' if passed(rows) else 'FAIL'}"])


def _context(report: Report) -> dict[str, str]:
    """What may differ and explain a change."""
    return {**report.versions, "artifact": report.artifact_key, "runtime": report.runtime}
