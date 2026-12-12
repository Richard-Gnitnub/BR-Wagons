"""Identity, immutable input inventory and owner-controlled verification records."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

SHA256 = re.compile(r"[a-f0-9]{64}")
OBJECT_ID = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
MODEL_ID = re.compile(r"[A-Z][A-Z0-9_-]*")
REVISION = re.compile(r"[A-Z][0-9]{2,}")
STATES = {"PASS", "FAIL", "BLOCKED", "NOT RUN", "NOT APPLICABLE"}


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle, object_pairs_hook=_object)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def contained(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if path.as_posix() != relative or path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError(f"Invalid repository-relative path: {relative!r}")
    current = root
    for part in path.parts:
        current /= part
        if current.is_symlink():
            raise ValueError(f"Unexpected symlink: {current}")
    return current


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


def checkout_identity(repo: Path, commit: str | None = None, tree: str | None = None) -> dict[str, Any]:
    if (repo / ".git").exists():
        actual_commit = git(repo, "rev-parse", "HEAD")
        actual_tree = git(repo, "rev-parse", "HEAD^{tree}")
        root = Path(git(repo, "rev-parse", "--show-toplevel"))
        if repo != root:
            raise ValueError("Run verification against the repository root")
        if (commit and commit != actual_commit) or (tree and tree != actual_tree):
            raise ValueError("Supplied commit or tree differs from the checkout")
        clean = not git(repo, "status", "--porcelain", "--untracked-files=all")
        return {"commit": actual_commit, "tree": actual_tree, "clean": clean, "identity": "git"}
    if not commit or not tree or not OBJECT_ID.fullmatch(commit) or not OBJECT_ID.fullmatch(tree):
        raise ValueError("Source export requires its verified Git commit and tree")
    return {"commit": commit, "tree": tree, "clean": True, "identity": "attested-export"}


def inventory(root: Path) -> dict[str, dict[str, str | int]]:
    if not root.is_dir():
        raise ValueError(f"Missing source directory: {root}")
    files: dict[str, dict[str, str | int]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"Unexpected source entry: {path}")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"size": path.stat().st_size, "sha256": sha256(path)}
    if not files:
        raise ValueError("Source inventory is empty")
    return files


def verify_inventory(source: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    expected = manifest["files"]
    if not isinstance(expected, dict) or not expected:
        raise ValueError("Manifest has no files")
    for name, entry in expected.items():
        contained(source, name)
        if (
            set(entry) != {"sha256", "size"}
            or not SHA256.fullmatch(entry["sha256"])
            or type(entry["size"]) is not int
            or entry["size"] < 0
        ):
            raise ValueError(f"Invalid file identity: {name}")
    actual = inventory(source)
    missing = sorted(expected.keys() - actual.keys())
    unexpected = sorted(actual.keys() - expected.keys())
    altered = sorted(name for name in expected.keys() & actual.keys() if expected[name] != actual[name])
    return {
        "status": "FAIL" if missing or unexpected or altered else "PASS",
        "files": len(actual),
        "missing": missing,
        "unexpected": unexpected,
        "altered": altered,
        "manufacturing_checksums": {
            name: entry["sha256"] for name, entry in actual.items() if name.startswith("Manufacture/")
        },
    }


def write_report(path: Path, data: dict[str, Any]) -> None:
    body = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        output.write(body)
