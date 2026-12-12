"""Verify and restore oversized original files stored in ordered Git parts."""

from __future__ import annotations

import hashlib
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any, BinaryIO

from .integrity import SHA256, contained, read_json, sha256

PART_SIZE = 64 * 1024 * 1024


def _parts(source: Path, relative: str, definition: Mapping[str, Any]) -> list[Path]:
    logical = contained(source, relative)
    if logical.exists():
        raise ValueError(f"Both a whole file and segmented copy exist: {relative}")
    size = definition["size"]
    digest = definition["sha256"]
    listed = definition["parts"]
    if type(size) is not int or size <= 0 or not isinstance(digest, str) or not SHA256.fullmatch(digest):
        raise ValueError(f"Invalid segmented identity: {relative}")
    count = (size + PART_SIZE - 1) // PART_SIZE
    expected = [f"{relative}.parts/{index:06}.part" for index in range(count)]
    if listed != expected:
        raise ValueError(f"Unexpected or missing part paths: {relative}")
    paths = [contained(source, name) for name in listed]
    for index, path in enumerate(paths):
        expected_size = min(PART_SIZE, size - PART_SIZE * index)
        if not path.is_file() or path.stat().st_size != expected_size:
            raise ValueError(f"Part length differs: {path}")
    return paths


def _stream(paths: list[Path], output: BinaryIO | None) -> str:
    digest = hashlib.sha256()
    for path in paths:
        with path.open("rb") as handle:
            while block := handle.read(1024 * 1024):
                digest.update(block)
                if output is not None:
                    output.write(block)
    return digest.hexdigest()


def verify_segmented(source: Path, records: Mapping[str, Any]) -> dict[str, Any]:
    for relative, definition in records.items():
        actual = _stream(_parts(source, relative, definition), None)
        if actual != definition["sha256"]:
            return {"status": "FAIL", "path": relative, "reason": "Logical file checksum differs"}
    return {"status": "PASS" if records else "NOT APPLICABLE", "files": sorted(records)}


def restore(source: Path, relative: str, definition: Mapping[str, Any], destination: Path) -> None:
    parts = _parts(source, relative, definition)
    if destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("Restore the file outside the immutable source directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as output:
        try:
            actual = _stream(parts, output)
            if actual != definition["sha256"]:
                raise ValueError(f"Logical file checksum differs: {relative}")
        except BaseException:
            output.close()
            destination.unlink()
            raise


def restore_wagon(repo: Path, model: str, relative: str, destination: Path) -> dict[str, Any]:
    registry = contained(repo, "registry/models.json")

    record = read_json(registry)["models"].get(model)
    if record != {"path": f"wagons/{model}"}:
        raise ValueError(f"Unknown wagon: {model}")
    root = contained(repo, record["path"])
    revision = read_json(contained(root, "model.json"))["revision"]
    manifest = read_json(contained(root, f"baselines/{revision}/manifest.json"))
    source = contained(root, f"sources/{revision}")
    if item := manifest.get("segmented_files", {}).get(relative):
        restore(source, relative, item, destination)
        checksum = item["sha256"]
    else:
        item = manifest["files"][relative]
        original = contained(source, relative)
        if sha256(original) != item["sha256"] or original.stat().st_size != item["size"]:
            raise ValueError(f"Original checksum or size differs: {relative}")
        if destination.resolve().is_relative_to(source.resolve()):
            raise ValueError("Restore the file outside the immutable source directory")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with original.open("rb") as incoming, destination.open("xb") as output:
            shutil.copyfileobj(incoming, output)
        checksum = item["sha256"]
    return {"status": "PASS", "model": model, "revision": revision, "file": relative, "sha256": checksum}
