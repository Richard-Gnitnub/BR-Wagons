"""Report identity and source controls use trusted, reproducible evidence."""

import json

import pytest

from br_wagons.checks import _baseline, _verification_scope
from br_wagons.integrity import inventory, read_json, sha256, verify_inventory, write_report


def test_source_add_delete_and_alter(tmp_path):
    for name in ("native", "requirement"):
        (tmp_path / name).write_text("record")
    original = {"files": inventory(tmp_path)}
    assert verify_inventory(tmp_path, original)["status"] == "PASS"

    (tmp_path / "native").write_text("defect")
    (tmp_path / "requirement").unlink()
    (tmp_path / "unexpected").write_text("new")
    result = verify_inventory(tmp_path, original)
    assert result["status"] == "FAIL"
    assert result["altered"] == ["native"]
    assert result["missing"] == ["requirement"]
    assert result["unexpected"] == ["unexpected"]


def test_rejects_deleted_or_weakened_requirements(tmp_path):
    record = tmp_path / "requirements/requirements.json"
    original = {"id": "SPA-001", "approval": "approved", "clearance": 0.1}
    write_report(record, {"requirements": [original]})
    for candidate in ([], [{**original, "clearance": 1.0}]):
        result = _baseline(tmp_path, tmp_path, "R01", {"requirements": candidate})
        assert result == {"status": "FAIL", "changed_approved_requirements": ["SPA-001"]}


def test_resealed_candidate_does_not_change_approved_baseline(tmp_path):
    model = tmp_path / "model"
    trusted = tmp_path / "policy"
    source = model / "sources/R01"
    source.mkdir(parents=True)
    path = source / "native"
    path.write_text("signed geometry")
    for root in (model, trusted):
        write_report(root / "baselines/R01/manifest.json", {"files": inventory(source)})
        write_report(root / "baselines/R01/manufacturing.json", {"approval": "approved"})
    originals = {key: sha256(trusted / "baselines/R01" / key)
                 for key in ("manifest.json", "manufacturing.json")}
    write_report(trusted / "baselines/approval.json", {"revision": "R01", **originals})
    assert _baseline(model, trusted, "R01", {"requirements": []})["status"] == "PASS"

    path.write_text("different geometry")
    (model / "baselines/R01/manifest.json").write_text(json.dumps({"files": inventory(source)}))
    result = _baseline(model, trusted, "R01", {"requirements": []})
    assert result["status"] == "FAIL"
    assert "Approved baseline record changed" in result["reason"]


def test_duplicate_json_and_report_overwrite_rejected(tmp_path):
    record = tmp_path / "report.json"
    record.write_text('{"status":"FAIL","status":"PASS"}')
    with pytest.raises(ValueError, match="Duplicate"):
        read_json(record)
    with pytest.raises(FileExistsError):
        write_report(record, {"status": "PASS"})


def test_historical_scope_cannot_qualify_successor_or_component_adoption(tmp_path):
    original = tmp_path / "model.json"
    write_report(original, {"revision": "R01"})
    assert _verification_scope("R01", original, [], None)["status"] == "PASS"
    assert _verification_scope("R02", original, [], None)["status"] == "BLOCKED"
    dependencies = ["Axle/R02"]
    assert _verification_scope("R01", original, dependencies, None)["status"] == "BLOCKED"
    assert _verification_scope("R01", original, dependencies, {"component_revisions": ["Axle/R01"]})["status"] == "BLOCKED"
    assert _verification_scope("R01", original, dependencies, {"component_revisions": dependencies})["status"] == "PASS"
