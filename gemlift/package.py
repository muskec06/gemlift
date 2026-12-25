# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Build a .deb with a compiled model and the application that uses it. Needs no dpkg."""

import gzip
import hashlib
import io
import json
import re
import tarfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from gemlift.apps.second import FOLDER, SETTINGS
from gemlift.board import load_profile
from gemlift.deploy import PACKAGE, onboard_files
from gemlift.model.manifest import ModelManifest
from gemlift.onboard.artifact import RECORD, read_record
from gemlift.tasks import Task, task_of

VERSION = re.compile(r"[0-9][A-Za-z0-9.+~]*(-[A-Za-z0-9.+~]+)?")
MAINTAINER = re.compile(r"[^<>\n]*[^<>\s] <[^<>@\s]+@[^<>@\s]+>")
START = """\
#!/bin/bash
# Reaching the accelerator may need root: then start this with sudo.
if [ -f {env_file} ]; then . {env_file} > /dev/null; fi
PYTHONPATH="${{PYTHONPATH:-}}" exec python3 -B /{base}/start.py --package /{base} "$@"
"""
# Started by path, so that Python does not search the user's current folder.
MAIN = "from gemlift.apps.{app} import main\n\nraise SystemExit(main())\n"
UNIT = """\
# Written by gemlift. Your options belong into /etc/default/{name}, not here.
[Unit]
Description={title}: {does}
StartLimitIntervalSec=0

[Service]
EnvironmentFile=/etc/default/{name}
ExecStart=/usr/bin/{name} $OPTIONS --out /var/lib/{name}/result --keep 100
WorkingDirectory=/var/lib/{name}
StateDirectory={name}
Restart=on-failure
RestartSec=10
KillSignal=SIGINT

[Install]
WantedBy=multi-user.target
"""
OPTIONS = """\
# Options of {name} when it starts with the board. Off until you say:
# sudo systemctl enable --now {name}
OPTIONS="/dev/video2"
"""
SCRIPTS = {
    "postinst": """\
#!/bin/sh
set -e
if [ "$1" = configure ] && [ -d /run/systemd/system ]; then
    systemctl daemon-reload
    systemctl try-restart {name}.service || true
fi
""",
    "prerm": """\
#!/bin/sh
set -e
if [ "$1" = remove ] && [ -d /run/systemd/system ]; then systemctl disable --now {name}.service || true; fi
""",
    "postrm": """\
#!/bin/sh
set -e
if [ -d /run/systemd/system ]; then systemctl daemon-reload || true; fi
if [ "$1" = purge ]; then rm -rf /var/lib/{name}; fi
""",
}
LABELS = """\

Files: {base}/{file}
Copyright: the authors of the label file
License: {license}
Comment: Class names from {url}
 SHA256 {sha256}
"""
COPYRIGHT = """\
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/

Files: *
Copyright: 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
License: Apache-2.0
Comment: gemlift's on-board code and the application.
"""
MODEL = """\

Files: {base}/{folder}/*
Copyright: the authors of the model
License: {license}
Comment: Compiled from {url}
 SHA256 {sha256}
"""


COMMON = (
    "boxes.py",
    "preprocess.py",
    "tiles.py",
    *(f"apps/{name}.py" for name in ("__init__", "shell", "track", "count", "send", "video")),
    "apps/video.html",
    "apps/LICENSE.gemscout",
)
"""Of gemlift itself, for every application."""
MIT = """\

Files: {base}/gemlift/apps/video.* {base}/gemlift/apps/track.py {base}/gemlift/tiles.py
Copyright: 2026 gemscout, 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
License: Apache-2.0 and Expat
"""


class PackageError(Exception):
    """The model cannot be packaged as asked."""


def package_name(model: str) -> str:
    return f"gemlift-{model.replace('_', '-')}"


def next_minor(sdk: str) -> str:
    """The first version that no longer fits: 11.0 -> 11.1~"""
    *head, last = sdk.split(".")
    return ".".join([*head, str(int(last) + 1)]) + "~"


def build(
    manifest: ModelManifest,
    folder: Path,
    version: str,
    maintainer: str,
    out: Path,
    models_dir: Path,
    then: "tuple[ModelManifest, Path] | None" = None,
) -> Path:
    """Write <name>_<version>_all.deb into `out`. The same inputs give the same bytes.

    `then`: a classification model and its compiled folder; it is asked about each object the first one finds.
    """
    record = _record(manifest, folder)
    if not VERSION.fullmatch(version):
        raise PackageError(f"not a Debian version: '{version}' (example: 1.0.0)")
    if not MAINTAINER.fullmatch(maintainer):
        raise PackageError(f"not a maintainer: '{maintainer}' (example: Ada Lovelace <ada@example.com>)")
    task = _task(manifest)
    app = task.application(manifest, models_dir)
    title = f"{manifest.name}-{then[0].name}" if then else manifest.name
    name = package_name(title)
    profile = load_profile(record["board"])
    base = f"usr/lib/{name}"
    files = {f"{base}/{path}": source.read_bytes() for path, source in onboard_files(record["board"]).items()}
    for path in (*COMMON, *app.files, f"apps/{app.module}.py"):
        files[f"{base}/gemlift/{path}"] = (PACKAGE / path).read_bytes()
    files |= _model_files(f"{base}/model", folder, record)
    files[f"{base}/app.json"] = json.dumps(app.settings, ensure_ascii=False).encode()
    files[f"{base}/start.py"] = MAIN.format(app=app.module).encode()
    files[f"usr/bin/{name}"] = START.format(env_file=profile.checks.env_file, base=base).encode()
    files[f"usr/lib/systemd/system/{name}.service"] = UNIT.format(name=name, title=title, does=app.does).encode()
    settings_file = f"etc/default/{name}"
    files[settings_file] = OPTIONS.format(name=name).encode()
    notice = COPYRIGHT + _notice(manifest, base, "model", "app.json")
    if then:
        files |= _model_files(f"{base}/{FOLDER}", then[1], _second_record(manifest, record, *then))
        settings = _task(then[0]).application(then[0], models_dir).settings
        files[f"{base}/{SETTINGS}"] = json.dumps(settings, ensure_ascii=False).encode()
        notice += _notice(then[0], base, FOLDER, SETTINGS)
    notice += MIT.format(base=base) + "".join(
        f" {line or '.'}\n" for line in (PACKAGE / COMMON[-1]).read_text(encoding="utf-8").splitlines()
    )
    files[f"usr/share/doc/{name}/copyright"] = notice.encode()

    keys = " and ".join(str(read_record(path)["key"]) for path in (folder, *([then[1]] if then else [])))
    edge_ai = profile.checks.sdk_package
    needs = ["bash", "python3 (>= 3.10)", "python3-numpy", "python3-pil"]
    needs += [f"{edge_ai} (>= {record['sdk']})", f"{edge_ai} (<< {next_minor(record['sdk'])})"]
    fields = {
        "Package": name,
        "Version": version,
        "Architecture": "all",
        "Maintainer": maintainer,
        "Installed-Size": str(sum(-(-len(content) // 1024) for content in files.values())),
        "Depends": ", ".join(needs),
        "Suggests": "python3-opencv",
        "Section": "science",
        "Priority": "optional",
        "Description": f"{title} {manifest.task} for {profile.name}\n"
        f" {app.does} with the board's accelerator.\n"
        f" Compiled for Edge AI SDK {record['sdk']}, artifact {keys}. Built with gemlift.",
    }
    control = "".join(f"{field}: {value}\n" for field, value in fields.items())
    sums = "".join(
        f"{hashlib.md5(files[path], usedforsecurity=False).hexdigest()}  {path}\n"
        for path in sorted(files)
        if path != settings_file
    )
    about = {"control": control, "md5sums": sums, "conffiles": f"/{settings_file}\n"}
    about |= {script: text.format(name=name) for script, text in SCRIPTS.items()}
    members = {
        "debian-binary": b"2.0\n",
        "control.tar.gz": _tar({path: text.encode() for path, text in about.items()}),
        "data.tar.gz": _tar(files),
    }
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{name}_{version}_all.deb"
    target.write_bytes(_ar(members))
    return target


def _record(manifest: ModelManifest, folder: Path) -> "dict[str, Any]":
    record = read_record(folder)
    if record["model_sha256"] != manifest.source.sha256:
        raise PackageError(f"{folder} was not made from the model of the manifest {manifest.name}")
    return record


def _second_record(
    manifest: ModelManifest, first: "dict[str, Any]", then: ModelManifest, folder: Path
) -> "dict[str, Any]":
    if manifest.detection is None or then.classification is None:
        raise PackageError("two models in a row: the first must find objects (detection), the second name them")
    record = _record(then, folder)
    for field in ("board", "sdk"):
        if record[field] != first[field]:
            raise PackageError(f"the models were compiled for different {field}s: {first[field]} and {record[field]}")
    return record


def _task(manifest: ModelManifest) -> Task:
    try:
        return task_of(manifest)
    except ValueError as exc:
        raise PackageError(str(exc)) from exc


def _model_files(target: str, folder: Path, record: "dict[str, Any]") -> dict[str, bytes]:
    return {f"{target}/{path}": (folder / path).read_bytes() for path in (RECORD, *record["files"])}


def _notice(manifest: ModelManifest, base: str, folder: str, settings: str) -> str:
    source = manifest.source
    text = MODEL.format(base=base, folder=folder, license=source.license, url=source.url, sha256=source.sha256)
    if labels := _task(manifest).label_source(manifest):
        about = {"license": labels.license, "url": labels.url, "sha256": labels.sha256}
        text += LABELS.format(base=base, file=settings, **about)
    return text


def _tar(files: Mapping[str, bytes]) -> bytes:
    """Everything owned by root, no times; programs in usr/bin and the package's scripts are executable."""
    folders = {str(parent) for path in files for parent in Path(path).parents if str(parent) != "."}
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as packed, tarfile.open(fileobj=packed, mode="w") as archive:
        for path in sorted({*folders, *files}):
            entry = tarfile.TarInfo(f"./{path}")
            entry.uname = entry.gname = "root"
            if path in files:
                entry.size = len(files[path])
                entry.mode = 0o755 if path.startswith("usr/bin/") or path in SCRIPTS else 0o644
                archive.addfile(entry, io.BytesIO(files[path]))
            else:
                entry.type, entry.mode = tarfile.DIRTYPE, 0o755
                archive.addfile(entry)
    return buffer.getvalue()


def _ar(members: Mapping[str, bytes]) -> bytes:
    parts = [b"!<arch>\n"]
    for name, content in members.items():
        header = f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(content):<10}`\n"
        parts += [header.encode(), content, b"\n" if len(content) % 2 else b""]
    return b"".join(parts)
