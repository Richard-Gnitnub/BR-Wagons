"""Release approval needs independent authority and evidence."""

from br_wagons.integrity import sha256, write_report
from br_wagons.release_control import physical_validation, release_approval


def test_requires_owner_review_and_matching_evidence(tmp_path):
    data, trusted = tmp_path / "candidate", tmp_path / "policy"
    register = {"requirements": [{"id": "SPA-001", "physical_validation_requirements": ["bearing fit"]}]}
    write_report(data / "requirements/requirements.json", register)
    evidence = data / "requirements/fit.json"
    write_report(evidence, {"bearing": "fit"})
    record = {
        "model": "SPA", "revision": "R01", "source_manifest_sha256": "test-manifest",
        "approved_by": "Richard-Gnitnub",
        "requirements": {"SPA-001": {"status": "PASS", "evidence": {"requirements/fit.json": sha256(evidence)}}},
    }
    write_report(data / "requirements/physical/R01.json", record)
    args = (data, trusted, "SPA", "R01", "test-manifest", register)
    assert physical_validation(*args)["status"] == "NOT RUN"
    write_report(trusted / "requirements/physical/R01.json", record)
    physical = physical_validation(*args)
    assert physical["status"] == "PASS"

    checks = {key: {"status": "PASS"} for key in (
        "source", "checkout", "manufacturing_contract", "baseline", "native", "manufacture", "traceability",
        "verification_scope"
    )}
    checks["baseline"]["identity"] = "test-baseline"
    checks["physical"] = physical
    release_args = (data, trusted, "SPA", "R01", checks, "test-manifest")
    assert release_approval(*release_args)["status"] == "BLOCKED"
    approval = {
        "schema": 1, "approved_by": "Richard-Gnitnub", "model": "SPA", "revision": "R01",
        "source_manifest_sha256": "test-manifest", "approved_baseline": "test-baseline",
        "physical_validation_sha256": physical["identity"],
        "requirements_sha256": sha256(data / "requirements/requirements.json"),
    }
    for root in (data, trusted):
        write_report(root / "baselines/releases/R01.json", approval)
    assert release_approval(*release_args)["status"] == "PASS"
    evidence.write_text("Different trial")
    assert physical_validation(*args)["status"] == "FAIL"
    checks["physical"] = physical_validation(*args)
    assert release_approval(*release_args)["status"] == "BLOCKED"
