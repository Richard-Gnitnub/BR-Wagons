"""Check wagon and component data using policy from the trusted checkout."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from engineering.adapters.verification import verify_manufacturing, verify_native

from .integrity import MODEL_ID, REVISION, contained, read_json, sha256, verify_inventory
from .release_control import physical_validation, release_approval
from .storage import verify_segmented


def _blocked(reason: str) -> dict[str, Any]:
    return {"status": "BLOCKED", "reason": reason}


def _requirement_rows(register: dict[str, Any]) -> dict[str, dict[str, Any]]:
    rows = register["requirements"]
    by_id = {row["id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate requirement IDs")
    return by_id


def trace_requirements(
    model: Path, register: dict[str, Any], source: Path, results: dict[str, Any]
) -> dict[str, Any]:
    rows = _requirement_rows(register)
    if not rows:
        return _blocked("Engineering requirements have yet to be established")
    checks: dict[str, Any] = {}
    for domain in ("native", "manufacture"):
        checks.update(results.get(domain, {}).get("checks", {}))
    requirements = {}
    for identifier, row in rows.items():
        errors: list[str] = []
        pending: list[str] = []
        stages = row["stages"]
        if row["approval"] not in {"candidate", "approved"} or not row["acceptance_criteria"]:
            errors.append("Missing approval state or acceptance criteria")
        for relative in row["evidence"]:
            path = contained(model, relative)
            if not path.is_file() or sha256(path) != row["evidence"][relative]:
                errors.append(f"Evidence identity differs: {relative}")
        for stage in ("native", "manufacturing_output", "printable_instance", "sliced", "physical"):
            definition = stages[stage]
            if definition.get("applicability") == "not-applicable" and definition.get("reason"):
                continue
            for relative in definition.get("files", []):
                if not contained(source, relative).is_file():
                    errors.append(f"{stage}: missing {relative}")
            ids = definition.get("checks", [])
            if stage == "physical":
                if results["physical"]["status"] != "PASS":
                    pending.append("physical")
            elif not ids or any(checks.get(key, {}).get("status") != "PASS" for key in ids):
                pending.append(stage)
        requirements[identifier] = {
            "status": "FAIL" if errors else "BLOCKED" if pending else "PASS",
            "digital": "FAIL" if errors else "BLOCKED" if [item for item in pending if item != "physical"] else "PASS",
            "pending": pending,
            "errors": errors,
        }
    return {
        "status": "FAIL" if any(row["errors"] for row in requirements.values()) else (
            "BLOCKED" if any(row["pending"] for row in requirements.values()) else "PASS"
        ),
        "requirements": requirements,
    }


def _baseline(model: Path, trusted: Path, revision: str, register: dict[str, Any]) -> dict[str, Any]:
    trusted_register = trusted / "requirements/requirements.json"
    if trusted_register.is_file():
        original = _requirement_rows(read_json(trusted_register))
        current = _requirement_rows(register)
        changed = sorted(key for key, row in original.items() if row.get("approval") == "approved"
                         and current.get(key) != row)
        if changed:
            return {"status": "FAIL", "changed_approved_requirements": changed}
    approval_path = trusted / "baselines/approval.json"
    if not approval_path.is_file():
        return _blocked("No independently approved baseline")
    approval = read_json(approval_path)
    approved_revision = approval["revision"]
    if not REVISION.fullmatch(approved_revision):
        raise ValueError("Invalid approved baseline revision")
    for filename in ("manifest.json", "manufacturing.json"):
        relative = f"baselines/{approved_revision}/{filename}"
        if sha256(contained(trusted, relative)) != approval[filename]:
            return {"status": "FAIL", "reason": f"Trusted baseline record mismatch: {filename}"}
        if sha256(contained(model, relative)) != approval[filename]:
            return {"status": "FAIL", "reason": f"Approved baseline record changed: {filename}"}
    approved_manifest = read_json(contained(trusted, f"baselines/{approved_revision}/manifest.json"))
    approved_source = model / "sources" / approved_revision
    result = verify_inventory(approved_source, approved_manifest)
    result.update({"revision": approved_revision, "identity": approval["manifest.json"]})
    if revision != approved_revision and result["status"] == "PASS":
        return {"status": "BLOCKED", "reason": "Candidate needs an owner-reviewed comparison",
                "approved_baseline": result}
    return result


def _check_model_metadata(model: Path, model_id: str) -> tuple[dict[str, Any], str]:
    metadata = read_json(contained(model, "model.json"))
    revision = metadata["revision"]
    if metadata["id"] != model_id or not REVISION.fullmatch(revision) or not metadata["permanent_identity"]:
        raise ValueError(f"Invalid model identity or revision: {model_id}")
    return metadata, revision


def _verification_scope(
    revision: str, previous_metadata: Path, dependencies: list[str], policy: dict[str, Any] | None
) -> dict[str, Any]:
    if dependencies and (policy is None or sorted(dependencies) != sorted(policy.get("component_revisions", []))):
        return _blocked("No independently controlled compatibility policy for the pinned component revisions")
    if policy is None and previous_metadata.is_file():
        if read_json(previous_metadata)["revision"] != revision:
            return _blocked("Successor revision needs an independently controlled semantic policy")
    return {"status": "PASS", "scope": "semantic" if policy is not None else "historical-source-integrity"}


def check_model(
    repo: Path,
    policy_root: Path,
    model_id: str,
    mode: str,
    identity: dict[str, Any],
    report_path: Path | None,
) -> dict[str, Any]:
    if not MODEL_ID.fullmatch(model_id):
        raise ValueError(f"Invalid wagon ID: {model_id}")
    registry = read_json(repo / "registry/models.json")["models"]
    if registry.get(model_id) != {"path": f"wagons/{model_id}"}:
        raise ValueError(f"Unknown wagon: {model_id}")
    model = contained(repo, f"wagons/{model_id}")
    metadata, revision = _check_model_metadata(model, model_id)
    dependencies = read_json(repo / "registry/dependencies.json")["requires"][model_id]
    trusted = contained(policy_root, f"wagons/{model_id}")
    source = contained(model, f"sources/{revision}")
    manifest_path = contained(model, f"baselines/{revision}/manifest.json")
    manifest = read_json(manifest_path)
    if (manifest["model"], manifest["revision"]) != (model_id, revision):
        raise ValueError("Import manifest identity differs")
    historical = contained(trusted, f"baselines/{revision}/manifest.json")
    registered = read_json(contained(model, "requirements/requirements.json"))
    manifest_sha = sha256(manifest_path)
    checks: dict[str, Any] = {"source": verify_inventory(source, manifest)}
    if checks["source"]["status"] == "PASS":
        checks["segmented_originals"] = verify_segmented(source, manifest.get("segmented_files", {}))
    contract_path = contained(model, f"baselines/{revision}/manufacturing.json")
    manufacturing = read_json(contract_path)
    expected_manufacturing = {
        name: item["sha256"] for name, item in manifest["files"].items()
        if name.startswith("Manufacture/") and not name.endswith("/.gitkeep")
    }
    tied_to_original = contained(trusted, f"baselines/{revision}/manufacturing.json")
    contract_matches = (
        (manufacturing["model"], manufacturing["revision"]) == (model_id, revision)
        and manufacturing["outputs"] == expected_manufacturing
        and (not tied_to_original.is_file() or sha256(tied_to_original) == sha256(contract_path))
    )
    checks["manufacturing_contract"] = {"status": "PASS" if contract_matches else "FAIL"}
    previous_metadata = contained(trusted, "model.json")
    if previous_metadata.is_file() and (
        read_json(previous_metadata)["permanent_identity"] != metadata["permanent_identity"]
    ):
        checks["identity"] = {"status": "FAIL", "reason": "Permanent model identity changed"}
    native_file = contained(source, metadata["native_master"])
    if (
        not native_file.is_file()
        or metadata["native_master"] not in manifest["files"]
        or sha256(native_file) != manifest["native_sha256"]
    ):
        raise ValueError("Native master missing from verified inventory")
    if historical.is_file() and sha256(historical) != manifest_sha:
        checks["source"] = {"status": "FAIL", "reason": "Immutable import manifest changed"}
    checks["baseline"] = _baseline(model, trusted, revision, registered)
    policy_path = contained(policy_root, f"engineering/standards/models/{model_id}.json")
    policy = read_json(policy_path) if policy_path.is_file() else None
    checks["verification_scope"] = _verification_scope(revision, previous_metadata, dependencies, policy)
    if not identity["clean"]:
        checks["checkout"] = {"status": "FAIL", "reason": "Tracked or untracked project changes"}
    else:
        checks["checkout"] = {"status": "PASS"}

    if mode in {"regression", "native", "manufacture", "traceability", "release"}:
        for domain, check in (("native", verify_native), ("manufacture", verify_manufacturing)):
            if mode in {"regression", domain, "traceability", "release"}:
                log = report_path.with_suffix(f".{domain}.log") if report_path else None
                checks[domain] = (
                    check(source, policy, log)
                    if policy is not None and checks["source"]["status"] == "PASS"
                    else _blocked("No independently controlled policy or source check failed")
                )
    checks["physical"] = physical_validation(model, trusted, model_id, revision, manifest_sha, registered)
    if mode in {"regression", "traceability", "release"}:
        checks["traceability"] = trace_requirements(model, registered, source, checks)
    checks["release"] = release_approval(model, trusted, model_id, revision, checks, manifest_sha)

    statuses = {name: data["status"] for name, data in checks.items()}
    mandatory = ["source", "checkout", "verification_scope"]
    if mode == "regression" and policy is not None:
        mandatory.extend(["native", "manufacture"])
    elif mode != "regression":
        mandatory.append(mode)
    status = "FAIL" if "FAIL" in statuses.values() else (
        "PASS" if all(statuses[name] == "PASS" for name in mandatory) else "BLOCKED"
    )
    digitally_verified = checks.get("traceability", {}).get("requirements", {})
    return {
        "schema": 1,
        **identity,
        "model": model_id,
        "revision": revision,
        "command": mode,
        "status": status,
        "engineering_status": "FAIL" if status == "FAIL" else (
            "PASS" if statuses.get("baseline") == "PASS"
            and digitally_verified
            and all(item["digital"] == "PASS" for item in digitally_verified.values())
            else "BLOCKED"
        ),
        "release_status": statuses["release"],
        "stage": (
            "Owner-approved engineering release" if statuses["release"] == "PASS"
            else "Physically validated model" if statuses["physical"] == "PASS"
            else "Imported historical candidate"
        ),
        "approved_baseline": checks["baseline"].get("identity"),
        "component_revisions": dependencies,
        "configuration_sha256": sha256(policy_path) if policy is not None else None,
        "source_manifest_sha256": manifest_sha,
        "toolchain": {name: data["toolchain"] for name, data in checks.items() if "toolchain" in data},
        "executed_tests": {name: sorted(data.get("checks", {})) for name, data in checks.items()},
        "manufacturing_checksums": checks["source"].get("manufacturing_checksums", {}),
        "outstanding_evidence": [name for name, value in statuses.items() if value not in {"PASS", "NOT APPLICABLE"}],
        "checks": checks,
        "started_utc": datetime.now(timezone.utc).isoformat(),
    }


def check_component(repo: Path, component: str, identity: dict[str, Any]) -> dict[str, Any]:
    registry = read_json(repo / "registry/dependencies.json")
    row = registry["components"].get(component)
    if row is None:
        raise ValueError(f"Unknown component revision: {component}")
    path = contained(repo, row["path"])
    contract = read_json(contained(path, "component.json"))
    if contract["id"] != component or contract["dependencies"] != registry["requires"][component]:
        raise ValueError("Component contract identity or dependencies differ from registry")
    for field in ("interfaces", "tolerances", "manufacturing_constraints", "interchangeability"):
        if not contract[field]:
            raise ValueError(f"Missing component contract field: {field}")
    result = verify_inventory(contained(path, "sources"), read_json(contained(path, "manifest.json")))
    return {"schema": 1, **identity, "component": component,
            "status": result["status"] if identity["clean"] else "FAIL",
            "dependencies": contract["dependencies"], "checks": {"source": result}}
