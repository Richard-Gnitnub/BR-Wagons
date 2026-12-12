"""Assemble and validate the mandatory regression gate using trusted policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

SHA_PATTERN = re.compile(r"[0-9a-f]{40}")
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*")
NATIVE_INFRASTRUCTURE = ("engineering/adapters/", "engineering/runtime/", "tests/integration/")


class GateError(ValueError):
    """A CI plan, input snapshot or report cannot be trusted."""


def object_id(value: object) -> str:
    if not isinstance(value, str) or not SHA_PATTERN.fullmatch(value):
        raise GateError(f"Invalid Git object identity: {value!r}")
    return value


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GateError(f"Cannot read JSON object {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise GateError(f"Expected JSON object in {path}")
    return value


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def plan_digest(plan: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def matrix(plan: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    if plan.get("schema") != 1:
        raise GateError("Unrecognised selection plan schema")
    object_id(plan.get("head"))
    object_id(plan.get("tree"))
    if type(plan.get("infrastructure")) is not bool or type(plan.get("documentation")) is not bool:
        raise GateError("Selection plan has invalid lightweight checks")
    native_infrastructure = plan.get("event") == "all" or any(
        path.startswith(NATIVE_INFRASTRUCTURE)
        for change in plan.get("changes", [])
        for path in change["paths"]
    )
    jobs = [{
        "kind": "lightweight",
        "id": "selection",
        "key": "lightweight",
        "runtime": "native" if native_infrastructure else "primary",
    }]
    for kind in ("component", "model"):
        targets = plan.get(f"{kind}s")
        if not isinstance(targets, dict):
            raise GateError(f"Selection plan has no {kind} map")
        for identifier, reasons in sorted(targets.items()):
            if not isinstance(identifier, str) or not ID_PATTERN.fullmatch(identifier):
                raise GateError(f"Invalid {kind} ID: {identifier!r}")
            if (
                not isinstance(reasons, list)
                or not reasons
                or any(not isinstance(reason, str) or not reason.strip() for reason in reasons)
            ):
                raise GateError(f"Missing selection reasons for {identifier}")
            key = hashlib.sha256(identifier.encode()).hexdigest()
            jobs.append({
                "kind": kind,
                "id": identifier,
                "key": f"{kind}-{key}",
                "runtime": "native" if kind == "model" else "primary",
            })
    if len(jobs) > 256:
        raise GateError("Selection exceeds GitHub Actions' 256-job matrix limit")
    return {"include": jobs}


def _entry(plan: dict[str, Any], key: str) -> dict[str, str]:
    for job in matrix(plan)["include"]:
        if job["key"] == key:
            return job
    raise GateError(f"Unexpected matrix job {key}")


def _validate_engineering_report(
    plan: dict[str, Any], entry: dict[str, str], report: dict[str, Any]
) -> None:
    expected = {
        "schema": 1,
        "commit": plan["head"],
        "tree": plan["tree"],
        "status": "PASS",
    }
    if entry["kind"] != "lightweight":
        expected[entry["kind"]] = entry["id"]
    for field, value in expected.items():
        if report.get(field) != value:
            raise GateError(f"{entry['id']} report has invalid {field}: {report.get(field)!r}")


def lightweight_report(plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": 1,
        "status": "PASS",
        "commit": plan["head"],
        "tree": plan["tree"],
        "infrastructure": plan["infrastructure"],
        "documentation": plan["documentation"],
        "protected_paths": plan.get("protected_paths", []),
    }


def record(
    plan: dict[str, Any],
    key: str,
    report: dict[str, Any],
    run_id: str,
    run_attempt: str,
    policy: str,
) -> dict[str, Any]:
    entry = _entry(plan, key)
    _validate_engineering_report(plan, entry, report)
    if entry["kind"] == "lightweight":
        reasons = ["Selection and candidate snapshot validation"]
        for check in ("infrastructure", "documentation"):
            if plan[check]:
                reasons.append(f"{check.capitalize()} checks")
    else:
        reasons = plan[f"{entry['kind']}s"][entry["id"]]
    return {
        "schema": 1,
        "run_id": run_id,
        "run_attempt": run_attempt,
        "policy_commit": object_id(policy),
        "plan_sha256": plan_digest(plan),
        "job": entry,
        "reasons": reasons,
        "report": report,
    }


def aggregate(
    plan: dict[str, Any],
    artifact_root: Path,
    *,
    selection_result: str,
    matrix_result: str,
    run_id: str,
    run_attempt: str,
    policy: str,
) -> dict[str, Any]:
    errors = []
    reports = []
    expected = matrix(plan)["include"]
    if selection_result != "success":
        errors.append(f"Selection job result: {selection_result}")
    if matrix_result != "success":
        errors.append(f"Matrix job result: {matrix_result}")
    expected_directories = {f"wagon-{run_attempt}-{entry['key']}" for entry in expected}
    actual_directories = (
        {entry.name for entry in artifact_root.iterdir()} if artifact_root.is_dir() else set()
    )
    for unexpected in sorted(actual_directories - expected_directories):
        errors.append(f"Unexpected report artifact: {unexpected}")
    for entry in expected:
        key = entry["key"]
        try:
            artifact = artifact_root / f"wagon-{run_attempt}-{key}" / "gate-record.json"
            receipt = read_json(artifact)
            if receipt != record(plan, key, receipt.get("report", {}), run_id, run_attempt, policy):
                raise GateError(f"Invalid run identity, selection or job metadata for {entry['id']}")
        except (AttributeError, GateError) as exc:
            errors.append(str(exc))
        else:
            reports.append(receipt)
    return {
        "schema": 1,
        "status": "FAIL" if errors else "PASS",
        "run_id": run_id,
        "run_attempt": run_attempt,
        "policy_commit": object_id(policy),
        "plan": plan,
        "plan_sha256": plan_digest(plan),
        "reports": reports,
        "errors": errors,
    }


def _git(repo: Path, *arguments: str) -> bytes:
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *arguments],
        check=False,
        capture_output=True,
    )
    if result.returncode != 0:
        message = result.stderr.decode(errors="replace").strip()
        raise GateError(f"Git {arguments[0]} failed: {message}")
    return result.stdout


def _safe_path(raw_path: bytes) -> PurePosixPath:
    decoded = raw_path.decode("utf-8")
    path = PurePosixPath(decoded)
    if (
        not path.parts
        or path.is_absolute()
        or path.as_posix() != decoded
        or any(part.casefold() in {".", "..", ".git"} for part in path.parts)
        or "\\" in decoded
        or any(ord(character) < 32 for character in decoded)
    ):
        raise GateError(f"Invalid snapshot path: {decoded!r}")
    return path


def snapshot(repo: Path, commit: str, destination: Path, *, tree: str) -> None:
    """Materialise regular Git blobs without checkout filters or source execution."""
    object_id(commit)
    object_id(tree)
    observed_tree = _git(repo, "rev-parse", "--verify", f"{commit}^{{tree}}").decode().strip()
    if observed_tree != tree:
        raise GateError("Candidate tree changed after selection")
    if destination.exists():
        raise GateError("Snapshot destination already exists")
    entries = []
    for row in _git(repo, "ls-tree", "-rz", "--full-tree", commit).split(b"\0"):
        if not row:
            continue
        fields, raw_path = row.split(b"\t", 1)
        mode, object_type, oid = fields.decode().split(" ")
        path = _safe_path(raw_path)
        if mode not in {"100644", "100755"} or object_type != "blob":
            raise GateError(f"Snapshot requires regular files: {path}")
        entries.append((object_id(oid), path))

    for oid, path in entries:
        target = destination.joinpath(*path.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            completed = subprocess.run(
                ["git", "--no-replace-objects", "-C", str(repo), "cat-file", "blob", oid],
                stdout=handle,
                check=False,
            )
        if completed.returncode:
            raise GateError(f"Cannot export verified Git blob for {path}")
    destination.mkdir(parents=True, exist_ok=True)


def check_documentation(repo: Path, plan: dict[str, Any]) -> None:
    """Validate changed Markdown and text documents as UTF-8, excluding deleted files."""
    for change in plan.get("changes", []):
        for filename in change["paths"]:
            relative = _safe_path(filename.encode("utf-8"))
            if relative.suffix.lower() not in {".md", ".rst", ".txt"}:
                continue
            path = repo.joinpath(*relative.parts)
            if path.is_file():
                content = path.read_text(encoding="utf-8")
                if "\0" in content:
                    raise GateError(f"Unexpected binary data in documentation file {relative}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    matrix_parser = sub.add_parser("matrix")
    matrix_parser.add_argument("--plan", type=Path, required=True)
    snapshot_parser = sub.add_parser("snapshot")
    snapshot_parser.add_argument("--repo", type=Path, required=True)
    snapshot_parser.add_argument("--plan", type=Path, required=True)
    snapshot_parser.add_argument("--destination", type=Path, required=True)
    light = sub.add_parser("lightweight")
    light.add_argument("--repo", type=Path, required=True)
    light.add_argument("--plan", type=Path, required=True)
    light.add_argument("--output", type=Path, required=True)
    receipt = sub.add_parser("record")
    receipt.add_argument("--plan", type=Path, required=True)
    receipt.add_argument("--key", required=True)
    receipt.add_argument("--report", type=Path, required=True)
    receipt.add_argument("--run-id", required=True)
    receipt.add_argument("--run-attempt", required=True)
    receipt.add_argument("--policy", required=True)
    receipt.add_argument("--output", type=Path, required=True)
    check = sub.add_parser("aggregate")
    check.add_argument("--plan", type=Path, required=True)
    check.add_argument("--artifacts", type=Path, required=True)
    check.add_argument("--selection-result", required=True)
    check.add_argument("--matrix-result", required=True)
    check.add_argument("--run-id", required=True)
    check.add_argument("--run-attempt", required=True)
    check.add_argument("--policy", required=True)
    check.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        plan = read_json(args.plan)
        if args.command == "matrix":
            print(json.dumps(matrix(plan), separators=(",", ":")))
        elif args.command == "snapshot":
            snapshot(args.repo, plan["head"], args.destination, tree=plan["tree"])
        elif args.command == "lightweight":
            if plan["documentation"]:
                check_documentation(args.repo, plan)
            write_json(args.output, lightweight_report(plan))
        elif args.command == "record":
            result = record(plan, args.key, read_json(args.report), args.run_id, args.run_attempt, args.policy)
            write_json(args.output, result)
        else:
            result = aggregate(
                plan,
                args.artifacts,
                selection_result=args.selection_result,
                matrix_result=args.matrix_result,
                run_id=args.run_id,
                run_attempt=args.run_attempt,
                policy=args.policy,
            )
            write_json(args.output, result)
            if result["errors"]:
                raise GateError("; ".join(result["errors"]))
    except (GateError, OSError, UnicodeError, KeyError) as exc:
        if args.command == "aggregate" and not args.output.is_file():
            write_json(
                args.output,
                {
                    "schema": 1,
                    "status": "FAIL",
                    "run_id": args.run_id,
                    "run_attempt": args.run_attempt,
                    "errors": [str(exc)],
                    "selection_result": args.selection_result,
                    "matrix_result": args.matrix_result,
                },
            )
        print(f"wagon-regression: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
