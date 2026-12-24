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

from gemlift.answers import class_names
from gemlift.board import load_profile
from gemlift.deploy import PACKAGE, onboard_files
from gemlift.model.manifest import ModelManifest
from gemlift.onboard.artifact import RECORD, read_record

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
LABELS = """\

Files: {base}/app.json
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

Files: {base}/model/*
Copyright: the authors of the model
License: {license}
Comment: Compiled from {url}
 SHA256 {sha256}
"""


VIDEO = ("apps/track.py", "apps/count.py", "apps/send.py", "apps/video.py", "apps/video.html", "apps/LICENSE.gemscout")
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


def build(manifest: ModelManifest, folder: Path, version: str, maintainer: str, out: Path, models_dir: Path) -> Path:
    """Write <name>_<version>_all.deb into `out`. The same inputs give the same bytes."""
    record = read_record(folder)
    if not VERSION.fullmatch(version):
        raise PackageError(f"not a Debian version: '{version}' (example: 1.0.0)")
    if not MAINTAINER.fullmatch(maintainer):
        raise PackageError(f"not a maintainer: '{maintainer}' (example: Ada Lovelace <ada@example.com>)")
    if record["model_sha256"] != manifest.source.sha256:
        raise PackageError(f"{folder} was not made from the model of this manifest")
    app, does, settings = _application(manifest, models_dir)
    name = package_name(manifest.name)
    profile = load_profile(record["board"])
    base = f"usr/lib/{name}"
    files = {f"{base}/{path}": source.read_bytes() for path, source in onboard_files(record["board"]).items()}
    for path in (
        "boxes.py",
        "classes.py",
        "classmap.py",
        "preprocess.py",
        "tiles.py",
        "apps/__init__.py",
        "apps/shell.py",
        f"apps/{app}.py",
        *VIDEO,
    ):
        files[f"{base}/gemlift/{path}"] = (PACKAGE / path).read_bytes()
    for path in (RECORD, *record["files"]):
        files[f"{base}/model/{path}"] = (folder / path).read_bytes()
    files[f"{base}/app.json"] = json.dumps(settings, ensure_ascii=False).encode()
    files[f"{base}/start.py"] = MAIN.format(app=app).encode()
    files[f"usr/bin/{name}"] = START.format(env_file=profile.checks.env_file, base=base).encode()
    source = manifest.source
    notice = COPYRIGHT.format(base=base, license=source.license, url=source.url, sha256=source.sha256)
    if manifest.classification and (labels := manifest.classification.labels):
        notice += LABELS.format(base=base, license=labels.license, url=labels.url, sha256=labels.sha256)
    notice += MIT.format(base=base) + "".join(
        f" {line or '.'}\n" for line in (PACKAGE / VIDEO[-1]).read_text(encoding="utf-8").splitlines()
    )
    files[f"usr/share/doc/{name}/copyright"] = notice.encode()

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
        **({"Suggests": "python3-opencv"} if app != "classify" else {}),
        "Section": "science",
        "Priority": "optional",
        "Description": f"{manifest.name} {manifest.task} for {profile.name}\n"
        f" {does} with the board's accelerator.\n"
        f" Compiled for Edge AI SDK {record['sdk']}, artifact {record['key']}. Built with gemlift.",
    }
    control = "".join(f"{field}: {value}\n" for field, value in fields.items())
    sums = "".join(f"{hashlib.md5(files[path], usedforsecurity=False).hexdigest()}  {path}\n" for path in sorted(files))
    members = {
        "debian-binary": b"2.0\n",
        "control.tar.gz": _tar({"control": control.encode(), "md5sums": sums.encode()}),
        "data.tar.gz": _tar(files),
    }
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{name}_{version}_all.deb"
    target.write_bytes(_ar(members))
    return target


def _application(manifest: ModelManifest, models_dir: Path) -> tuple[str, str, dict[str, Any]]:
    """(module in gemlift/apps, what it does, its settings)"""
    if detection := manifest.detection:
        settings: dict[str, Any] = detection.model_dump(mode="json")
        return "detect", "Finds objects in images", settings
    if classification := manifest.classification:
        settings = {"logits": classification.output == "logits", "classes": class_names(manifest, models_dir)}
        return "classify", "Says what is on images", settings
    if segmentation := manifest.segmentation:
        return "segment", "Says what each pixel of images belongs to", segmentation.model_dump(mode="json")
    raise PackageError(f"{manifest.name}: needs the section 'detection', 'classification' or 'segmentation'")


def _tar(files: Mapping[str, bytes]) -> bytes:
    """Everything owned by root, no times; programs in usr/bin are executable."""
    folders = {str(parent) for path in files for parent in Path(path).parents if str(parent) != "."}
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as packed, tarfile.open(fileobj=packed, mode="w") as archive:
        for path in sorted({*folders, *files}):
            entry = tarfile.TarInfo(f"./{path}")
            entry.uname = entry.gname = "root"
            if path in files:
                entry.size = len(files[path])
                entry.mode = 0o755 if path.startswith("usr/bin/") else 0o644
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
