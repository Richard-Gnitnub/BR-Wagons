"""Exact byte recovery for logically single source files."""

import hashlib

import pytest

from br_wagons import storage


def test_verifies_and_restores_whole_original(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "PART_SIZE", 4)
    source = tmp_path / "sources"
    part_dir = source / "Source/original.zip.parts"
    part_dir.mkdir(parents=True)
    definition = {
        "sha256": hashlib.sha256(b"original").hexdigest(),
        "size": 8,
        "parts": ["Source/original.zip.parts/000000.part", "Source/original.zip.parts/000001.part"],
    }
    (part_dir / "000000.part").write_bytes(b"orig")
    (part_dir / "000001.part").write_bytes(b"inal")
    assert storage.verify_segmented(source, {"Source/original.zip": definition})["status"] == "PASS"
    output = tmp_path / "restored.zip"
    storage.restore(source, "Source/original.zip", definition, output)
    assert output.read_bytes() == b"original"

    (part_dir / "000001.part").write_bytes(b"edit")
    assert storage.verify_segmented(source, {"Source/original.zip": definition})["status"] == "FAIL"
    with pytest.raises(ValueError, match="Logical file checksum"):
        storage.restore(source, "Source/original.zip", definition, tmp_path / "failed.zip")
    assert not (tmp_path / "failed.zip").exists()
