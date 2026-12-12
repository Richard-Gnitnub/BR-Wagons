"""Shared validation for data-only engineering contracts."""

import hashlib
import json
import math
from pathlib import Path, PurePosixPath
from typing import Any

Record = dict[str, Any]


def require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_path(root: Path, name: str) -> Path:
    relative = PurePosixPath(name)
    require(
        bool(relative.parts) and not relative.is_absolute()
        and ".." not in relative.parts and relative.as_posix() == name,
        f"Invalid source path {name!r}",
    )
    path = root
    for piece in relative.parts:
        path /= piece
        require(not path.is_symlink(), f"Symlink at source path {path}")
    require(path.is_file(), f"Missing source file {name}")
    return path


def trusted_record(root: Path, entry: Record) -> Any:
    path = source_path(root, entry["path"])
    require(sha256(path) == entry["sha256"], f"Witness digest changed: {entry['path']}")
    return json.loads(path.read_text(encoding="utf-8"))


def close(actual: float, expected: float, tolerance: float, detail: str) -> None:
    require(
        math.isclose(actual, expected, rel_tol=0.0, abs_tol=tolerance),
        f"{detail}: measured {actual:.8g}, expected {expected:.8g} ± {tolerance:g}",
    )


def maximum_delta(first: Any, second: Any) -> float:
    return max(abs(a - b) for a, b in zip(first, second, strict=True))


def summary(checks: dict[str, Record]) -> Record:
    states = {entry["status"] for entry in checks.values()}
    require(
        bool(states) and states <= {"PASS", "FAIL", "BLOCKED", "NOT RUN", "NOT APPLICABLE"},
        f"Missing or invalid check results: {sorted(states)}",
    )
    status = next(
        (state for state in ("FAIL", "BLOCKED", "NOT RUN", "PASS") if state in states),
        "NOT APPLICABLE",
    )
    return {"status": status, "checks": checks}
