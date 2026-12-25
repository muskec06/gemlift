# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import hashlib
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from gemlift import cli
from gemlift.backends import vendor_sets
from gemlift.backends.vendor import VendorSet
from gemlift.commands import vendor as commands
from gemlift.schema import SchemaError

runner = CliRunner()


@pytest.fixture
def listing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A vendor.yaml with two local files, used by the CLI instead of the real one."""
    files: list[dict[str, str]] = []
    for name in ("b.tar.gz", "a.whl"):
        source = tmp_path / "remote" / name
        source.parent.mkdir(exist_ok=True)
        source.write_bytes(name.encode())
        files.append({"name": name, "url": source.as_uri(), "purpose": "test"})
    path = tmp_path / "vendor.yaml"
    path.write_text(yaml.safe_dump({"backend": "x", "release": "1", "sdk": ["1"], "license_note": "n", "files": files}))
    monkeypatch.setattr(commands, "vendor_sets", lambda: [VendorSet(path)])
    return path


def vendor(tmp_path: Path, command: str) -> tuple[int, str]:
    result = runner.invoke(cli.app, ["vendor", command, "--vendor-dir", str(tmp_path / "vendor")])
    return result.exit_code, result.output


def test_shipped_lists_are_valid() -> None:
    (tidl,) = vendor_sets()
    assert tidl.list.release == "11_00_06_00"
    assert all(tidl.list.release in file.url for file in tidl.list.files)
    assert set(tidl.hashes) <= {file.name for file in tidl.list.files}


def test_fetch_refuses_unrecorded_files(listing: Path, tmp_path: Path) -> None:
    code, output = vendor(tmp_path, "fetch")
    assert code == 1
    assert "b.tar.gz: no recorded SHA256" in output
    assert not (tmp_path / "vendor").exists()


def test_record_then_fetch(listing: Path, tmp_path: Path) -> None:
    assert vendor(tmp_path, "record")[0] == 0
    names = ["a.whl", "b.tar.gz"]
    expected = "".join(f"{hashlib.sha256(n.encode()).hexdigest()}  {n}\n" for n in names)
    assert (tmp_path / "vendor.sha256").read_text() == expected
    assert "already there" in vendor(tmp_path, "fetch")[1]
    copy = tmp_path / "vendor" / "x" / "1" / "a.whl"
    copy.write_bytes(b"damaged")
    assert "damaged" in vendor(tmp_path, "status")[1]
    assert "a.whl: downloaded, SHA256 OK" in vendor(tmp_path, "fetch")[1]
    assert copy.read_bytes() == b"a.whl"


def test_a_changed_source_is_refused_and_never_recorded_again(listing: Path, tmp_path: Path) -> None:
    vendor(tmp_path, "record")
    before = (tmp_path / "vendor.sha256").read_text()
    (tmp_path / "remote" / "a.whl").write_bytes(b"changed")
    (tmp_path / "vendor" / "x" / "1" / "a.whl").unlink()
    assert "a.whl: already recorded, kept" in vendor(tmp_path, "record")[1]
    code, output = vendor(tmp_path, "fetch")
    assert code == 1
    assert "SHA256 mismatch" in output
    assert (tmp_path / "vendor.sha256").read_text() == before


def test_first_hash_survives_a_failure_on_the_second(listing: Path, tmp_path: Path) -> None:
    (tmp_path / "remote" / "a.whl").unlink()
    assert vendor(tmp_path, "record")[0] == 1
    assert "b.tar.gz" in (tmp_path / "vendor.sha256").read_text()


def test_bad_hash_file(listing: Path, tmp_path: Path) -> None:
    (tmp_path / "vendor.sha256").write_text("abc  a.whl\n")
    with pytest.raises(SchemaError, match="line 1"):
        VendorSet(listing)
    assert vendor(tmp_path, "status")[0] == 1
