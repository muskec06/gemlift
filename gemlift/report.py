# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Measurement report: values together with everything needed to repeat or compare them."""

import statistics
from pathlib import Path
from typing import Any, Literal

from gemlift.schema import Strict

FILE = "measurements.json"
SAMPLE_UNITS = {
    "latency": ("latency_ms", "ms"),
    "accelerator_time": ("accelerator_ms", "ms"),
    "cpu_time": ("cpu_ms", "ms"),
}


class Measurement(Strict):
    metric: str
    value: float
    unit: str
    samples: int


class Report(Strict):
    format: Literal[1] = 1
    model: str
    artifact_key: str
    model_sha256: str
    board: str | None
    """None: not measured on a board."""
    versions: dict[str, str]
    runtime: str
    user: str
    ran_on: Literal["accelerator", "accelerator+cpu", "cpu", "emulation"]
    commit: str | None
    """gemlift commit on the PC."""
    input: str
    """"random", or the SHA256 of the input image or set."""
    measurements: tuple[Measurement, ...]


def timing_measurements(timing: "dict[str, Any]") -> tuple[Measurement, ...]:
    """Statistics of run.json's `timing`; p90 by nearest rank."""
    result: list[Measurement] = []
    for name, (key, unit) in SAMPLE_UNITS.items():
        samples: list[float] = sorted(timing["samples"][key])
        count = len(samples)
        values = {"median": statistics.median(samples)}
        if name == "latency":
            values |= {"p90": samples[-(-count * 9 // 10) - 1], "min": samples[0], "max": samples[-1]}
        result += [
            Measurement(metric=f"{name}_{statistic}", value=round(value, 3), unit=unit, samples=count)
            for statistic, value in values.items()
        ]
    peak = round(timing["peak_memory_mb"], 1)
    return (*result, Measurement(metric="peak_memory", value=peak, unit="MB", samples=1))


def make_report(
    run: "dict[str, Any]", measurements: tuple[Measurement, ...], input_id: str, commit: str | None
) -> Report:
    """`run`: run.json's content."""
    return Report(
        model=run["name"],
        artifact_key=run["key"],
        input=input_id,
        commit=commit,
        measurements=measurements,
        **{name: run[name] for name in ("model_sha256", "board", "versions", "runtime", "user", "ran_on")},
    )


def write_report(report: Report, folder: Path) -> Path:
    path = folder / FILE
    path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def report_text(report: Report) -> str:
    place = report.board or "this PC"
    versions = ", ".join(f"{name} {value}" for name, value in sorted(report.versions.items()) if value)
    lines = [
        f"{report.model} ({report.artifact_key}) on {place}: {report.ran_on}",
        "; ".join(part for part in (versions, report.runtime, report.user and f"user {report.user}") if part),
    ]
    lines += [f"  {m.metric:<24}{m.value:>10} {m.unit}  ({m.samples} samples)" for m in report.measurements]
    if report.ran_on not in ("accelerator", "accelerator+cpu"):
        lines.append(
            f"measured in {report.ran_on}, not on the accelerator"
            if report.ran_on == "emulation"
            else "measured on the cpu"
        )
    return "\n".join(lines)
