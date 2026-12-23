# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Pinned vendor files: named in <backend>/vendor.yaml, hashes in <backend>/vendor.sha256.

Vendor files are downloaded by each user into vendor/ and never committed (D-003).
"""

import re
from pathlib import Path

from pydantic import Field

from gemlift.download import FetchError, download, file_sha256
from gemlift.schema import SchemaError, Strict, load_yaml

HASH_LINE = re.compile(r"^([0-9a-f]{64})  (\S+)$")


class VendorFile(Strict):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    url: str = Field(pattern=r"^(https|file)://")
    purpose: str


class VendorList(Strict):
    backend: str
    release: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    sdk: tuple[str, ...] = Field(min_length=1)
    """Versions of the board's SDK that this release compiles for."""
    license_note: str
    files: tuple[VendorFile, ...] = Field(min_length=1)


class VendorSet:
    """The files of one backend release: what they are, their recorded hashes, where they go."""

    def __init__(self, list_path: Path) -> None:
        self.list = load_yaml(list_path, VendorList)
        self.hash_path = list_path.with_suffix(".sha256")
        self.hashes = _read_hashes(self.hash_path)

    def path(self, file: VendorFile, vendor_dir: Path) -> Path:
        return vendor_dir / self.list.backend / self.list.release / file.name

    def state(self, file: VendorFile, vendor_dir: Path) -> str:
        """verified | damaged | missing | not recorded"""
        path = self.path(file, vendor_dir)
        if file.name not in self.hashes:
            return "not recorded"
        if not path.is_file():
            return "missing"
        return "verified" if file_sha256(path) == self.hashes[file.name] else "damaged"

    def fetch(self, file: VendorFile, vendor_dir: Path) -> bool:
        """Download unless a verified copy exists; True if downloaded. Refuses a file without a recorded hash."""
        state = self.state(file, vendor_dir)
        if state == "not recorded":
            raise FetchError(f"{file.name}: no recorded SHA256; run 'gemlift vendor record' once and commit the result")
        if state == "verified":
            return False
        download(file.url, self.path(file, vendor_dir), self.hashes[file.name])
        return True

    def record(self, file: VendorFile, vendor_dir: Path) -> str | None:
        """Download a file that has no hash yet and record it. Never replaces a recorded hash (returns None)."""
        if file.name in self.hashes:
            return None
        self.hashes[file.name] = download(file.url, self.path(file, vendor_dir), None)
        lines = [f"{value}  {name}\n" for name, value in sorted(self.hashes.items())]
        self.hash_path.write_text("".join(lines), encoding="utf-8")
        return self.hashes[file.name]


def _read_hashes(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    hashes: dict[str, str] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        match = HASH_LINE.match(line)
        if match is None or match[2] in hashes:
            raise SchemaError(path, [f"line {number}: expected one '<sha256>  <file name>' per file"])
        hashes[match[2]] = match[1]
    return hashes
