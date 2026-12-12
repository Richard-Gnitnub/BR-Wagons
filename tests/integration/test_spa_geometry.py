"""Exercise SPA's released bytes and disposable defect controls end to end."""

import json
import os
from pathlib import Path

from engineering.adapters.common import sha256
from engineering.adapters.verification import verify_manufacturing, verify_native

_ROOT = Path(__file__).resolve().parents[2]
_SOURCE = Path(os.environ.get("BR_WAGONS_TEST_SPA_SOURCE", _ROOT / "wagons/SPA/sources/R01"))
_POLICY = _ROOT / "engineering" / "standards" / "models" / "SPA.json"


def test_spa_native_and_isolated_defects(tmp_path: Path) -> None:
    policy = json.loads(_POLICY.read_text(encoding="utf-8"))
    master = _SOURCE / policy["master"]
    checksum = sha256(master)
    report = verify_native(_SOURCE, policy, tmp_path / "native.log")
    checks = report["checks"]
    assert report["status"] == "PASS", {key: row for key, row in checks.items() if row["status"] != "PASS"}
    assert report["toolchain"]["freecad"] == "1.1.4"
    assert report["master_sha256"] == checksum == sha256(master)
    assert checks["CAD-INVENTORY"]["components"] == 93
    assert checks["CAD-VIEWS"]["linked_instances"] == 160
    assert checks["CAD-PARAMETERS"]["restored_copy_reopened"]
    assert checks["CAD-SWEEP"]["sampled_yaw"]["coupler-A"]["angles"] == [-15, 15, 1]
    assert checks["CAD-RUNNING-SCREEN"]["restricted_cases"] > 0
    defects = checks["CAD-DEFECTS"]["detections"]
    assert set(defects) == {
        "deleted-bearing-bore",
        "missing-carrier-fixing-hole",
        "missing-wheelset",
        "displaced-axle",
        "reduced-running-clearance",
        "broken-thickness-expression",
        "missing-brake-component",
        "incorrect-coupling-height",
        "missing-load-locator",
        "reduced-door-wall",
    }
    assert all(row["observed_check_status"] == "FAIL" for row in defects.values())


def test_spa_actual_print_items_and_isolated_defects(tmp_path: Path) -> None:
    policy = json.loads(_POLICY.read_text(encoding="utf-8"))
    report = verify_manufacturing(_SOURCE, policy, tmp_path / "manufacturing.log")
    checks = report["checks"]
    assert report["status"] == "PASS", {key: row for key, row in checks.items() if row["status"] != "PASS"}
    assert len(checks["MFG-STL"]["outputs"]) == 76
    assert len(checks["MFG-STEP"]["files"]) == 2
    assert len(checks["MFG-3MF"]["plates"]) == 6
    assert checks["MFG-3MF"]["printable_instances"] == 76
    assert len(checks["MFG-FEATURES"]["features"]) == 11
    assert checks["MFG-ARCHIVED-SLICE"]["fresh_slice"] == "NOT RUN"
    defects = checks["MFG-DEFECTS"]
    assert defects["checksum_gate_bypassed_for_disposable_inputs"]
    assert defects["detections"]["disconnected-printable-regions"]["observed_check_status"] == "FAIL"
    assert defects["detections"]["infilled-bearing-coupon-stl"]["observed_check_status"] == "FAIL"
    assert defects["detections"]["missing-printable-instance-retained-mesh"]["observed_check_status"] == "FAIL"
