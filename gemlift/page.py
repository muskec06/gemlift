# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""One HTML file about a compiled model, from its record and from what was measured. Needs no network to read."""

import base64
import importlib
import io
import json
from collections.abc import Iterable, Sequence
from html import escape
from pathlib import Path
from typing import Any

from gemlift.backends import CompileResult
from gemlift.baseline import load_report
from gemlift.board import load_profile
from gemlift.onboard.artifact import read_record
from gemlift.preprocess import open_upright
from gemlift.report import FILE as MEASUREMENTS
from gemlift.report import Report

ANSWERS = "answers.json"
"""Written by `gemlift try`: run, and per image name, answer and picture (a file next to it, or a path)."""
WIDTH = 480
STYLE = """
:root { color-scheme: light dark; --line: #8885; --soft: #8882; }
body { font: 16px/1.5 system-ui, sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }
h1 { margin-bottom: 0; } h2 { margin-top: 2.5rem; }
table { border-collapse: collapse; } .wide { overflow-x: auto; }
th, td { text-align: left; padding: .3rem .8rem .3rem 0; border-bottom: 1px solid var(--line); vertical-align: top; }
td.number { text-align: right; font-variant-numeric: tabular-nums; }
td { overflow-wrap: break-word; } code, .names td { overflow-wrap: anywhere; }
.names td:first-child { width: 40%; }
.missing { background: var(--soft); padding: .6rem .8rem; }
.images { display: grid; grid-template-columns: repeat(auto-fill, minmax(16rem, 1fr)); gap: 1rem; }
figure { margin: 0; } img { width: 100%; height: auto; }
"""


def model_page(folder: Path, out: Path) -> str:
    """`folder`: the compiled model. `out`: where `try`, `measure` and `accuracy` put their folders."""
    record = read_record(folder)
    result = CompileResult.model_validate(record["result"])
    board = load_profile(record["board"]).name
    reports, runs = _reports(out, record["key"]), _answers(out, record["key"])
    parts = [
        f"<h1>{escape(record['name'])}</h1>",
        f"<p>Compiled for {escape(board)}, Edge AI SDK {escape(record['sdk'])}</p>",
        *_layers(result),
        *_measured(reports, board),
        *_seen(runs, board),
        *_origin(record),
    ]
    head = f'<meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(record["name"])}'
    body = "\n".join(parts)
    head = f"<head>{head}</title><style>{STYLE}</style></head>"
    return f'<!doctype html>\n<html lang="en">\n{head}\n<body>\n{body}\n</body>\n</html>\n'


def _table(head: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    def cell(value: object) -> str:
        return f'<td class="number">{value}</td>' if isinstance(value, (int, float)) else f"<td>{value}</td>"

    lines = ["".join(f"<th>{escape(name)}</th>" for name in head)] if head else []
    lines += ["".join(map(cell, row)) for row in rows]
    kind = "wide" if head else "names"
    return f'<div class="{kind}"><table>{"".join(f"<tr>{line}</tr>" for line in lines)}</table></div>'


def _layers(result: CompileResult) -> list[str]:
    parts = [
        "<h2>Where the layers go</h2>",
        f"<p>{result.offloaded} of {result.nodes} nodes are for the accelerator, in {result.subgraphs} part(s). "
        "This is the compiler's plan, not a measurement.</p>",
    ]
    if result.cpu_nodes:
        rows = [(escape(node.op), escape(node.name), escape(node.reason)) for node in result.cpu_nodes]
        parts.append(_table(("Stays on the CPU", "Name", "Reason"), rows))
    return parts


def _place(ran_on: str, on_board: bool, board: str) -> str:
    if on_board:
        return f"{board}, {ran_on}"
    return "PC, emulation of the accelerator" if ran_on == "emulation" else f"PC, {ran_on}"


def _measured(reports: list[Report], board: str) -> list[str]:
    parts = ["<h2>Measured</h2>"]
    rows = [
        (escape(_place(report.ran_on, report.board is not None, board)), escape(m.metric), m.value, m.unit, m.samples)
        for report in reports
        for m in report.measurements
    ]
    if rows:
        parts.append(_table(("Where", "What", "Value", "Unit", "Samples"), rows))
    if not any(report.board for report in reports):
        parts.append('<p class="missing">Not measured on a board: speed on the board is unknown.</p>')
    return parts


def _seen(runs: "list[dict[str, Any]]", board: str) -> list[str]:
    parts: list[str] = []
    for run in runs:
        parts.append(f"<h2>Answers: {escape(_place(run['ran_on'], run['board'] is not None, board))}</h2>")
        figures: list[str] = []
        for entry in run["answers"]:
            path, text = Path(entry["picture"]), escape(f"{entry['image']}: {entry['answer']}")
            if path.is_file():
                shown = f'<img alt="" src="{_picture(path)}"><figcaption>{text}</figcaption>'
            else:
                shown = f"<figcaption>{text} (picture not found)</figcaption>"
            figures.append(f"<figure>{shown}</figure>")
        parts.append(f'<div class="images">{"".join(figures)}</div>')
    return parts


def _picture(path: Path) -> str:
    """A small copy as a data address."""
    image = open_upright(str(path)).convert("RGB")
    image.thumbnail((WIDTH, WIDTH), importlib.import_module("PIL.Image").BILINEAR)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=80)
    return f"data:image/jpeg;base64,{base64.b64encode(buffer.getvalue()).decode()}"


def _origin(record: "dict[str, Any]") -> list[str]:
    source, spec, tools = record["source"], record["input"], record["toolchain"]
    rows = [
        ("Model file", f"<code>{escape(source['url'].rpartition('/')[2])}</code>"),
        ("SHA256", f"<code>{escape(source['sha256'])}</code>"),
        ("License", escape(source["license"])),
        ("Input", f"{escape(spec['name'])}, {' x '.join(map(str, spec['shape']))}, {escape(spec['dtype'])}"),
        ("Calibration", f"<code>{escape(record['calibration'])}</code>"),
        ("Compiler", f"{escape(tools['backend'])} {escape(tools['release'])}"),
        *((escape(name), f"<code>{escape(str(value))}</code>") for name, value in sorted(tools["options"].items())),
        ("Artifact", f"<code>{escape(record['key'])}</code>"),
    ]
    return [
        "<h2>How it was made</h2>",
        _table((), rows),
        "<p>Written by gemlift, an independent community project.</p>",
    ]


def _reports(out: Path, key: str) -> list[Report]:
    """The newest report for each place and kind of measurement; the board first."""
    newest: dict[tuple[bool, str, tuple[str, ...]], Report] = {}
    for path in sorted(out.glob(f"*/{MEASUREMENTS}")):
        report = load_report(path)
        if report.artifact_key == key:
            names = tuple(measurement.metric for measurement in report.measurements)
            newest[(report.board is None, report.ran_on, names)] = report
    return [newest[kind] for kind in sorted(newest)]


def _answers(out: Path, key: str) -> "list[dict[str, Any]]":
    """The newest `try` for each place; the board first."""
    newest: dict[tuple[bool, str], dict[str, Any]] = {}
    for path in sorted(out.glob(f"*/{ANSWERS}")):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run["key"] == key:
            newest[(run["board"] is None, run["ran_on"])] = run
    return [newest[place] for place in sorted(newest)]
