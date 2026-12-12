"""Validate evidence recorded under independently controlled release policy."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .integrity import contained, read_json, sha256

OWNER = "Richard-Gnitnub"


def _evidence(model: Path, artifacts: dict[str, str]) -> bool:
    return bool(artifacts) and all(
        (path := contained(model, name)).is_file() and sha256(path) == expected
        for name, expected in artifacts.items()
    )


def physical_validation(
    model: Path, trusted: Path, model_id: str, revision: str, manifest_sha: str, register: dict[str, Any]
) -> dict[str, Any]:
    relative = f"requirements/physical/{revision}.json"
    trusted_record = contained(trusted, relative)
    record = contained(model, relative)
    if not trusted_record.is_file():
        return {"status": "NOT RUN", "reason": "No owner-reviewed physical trial record"}
    required = {
        row["id"] for row in register["requirements"]
        if row.get("physical_validation_requirements")
    }
    report = read_json(trusted_record)
    if (
        not record.is_file() or sha256(record) != sha256(trusted_record)
        or not required or set(report["requirements"]) != required or report["approved_by"] != OWNER
        or (report["model"], report["revision"], report["source_manifest_sha256"]) != (
            model_id, revision, manifest_sha
        )
    ):
        return {"status": "FAIL", "reason": "Physical record authority, coverage or identity differs"}
    failed = [
        identifier for identifier, item in report["requirements"].items()
        if item["status"] != "PASS" or not _evidence(model, item["evidence"])
    ]
    return {
        "status": "FAIL" if failed else "PASS",
        "failed_requirements": failed,
        "identity": sha256(trusted_record),
    }


def release_approval(
    model: Path, trusted: Path, model_id: str, revision: str, checks: dict[str, Any], manifest_sha: str
) -> dict[str, Any]:
    mandatory = {"source", "checkout", "manufacturing_contract", "baseline", "native", "manufacture",
                 "traceability", "physical", "verification_scope"}
    pending = sorted(key for key in mandatory if checks.get(key, {}).get("status") != "PASS")
    if pending:
        return {"status": "BLOCKED", "outstanding": pending}
    relative = f"baselines/releases/{revision}.json"
    policy = contained(trusted, relative)
    candidate = contained(model, relative)
    if not policy.is_file():
        return {"status": "BLOCKED", "reason": "Owner release approval is absent"}
    approval = read_json(policy)
    expected = {
        "schema": 1, "approved_by": OWNER, "model": model_id, "revision": revision,
        "source_manifest_sha256": manifest_sha, "approved_baseline": checks["baseline"]["identity"],
        "physical_validation_sha256": checks["physical"]["identity"],
        "requirements_sha256": sha256(contained(model, "requirements/requirements.json")),
    }
    if not candidate.is_file() or sha256(candidate) != sha256(policy) or approval != expected:
        return {"status": "FAIL", "reason": "Owner release record, requirements or evidence identity differs"}
    return {"status": "PASS", "identity": sha256(policy)}
