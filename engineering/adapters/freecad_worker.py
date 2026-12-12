"""Native worker launched by the independently pinned FreeCAD Python."""

import json
import platform
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import FreeCAD as App
import Part

# The caller supplies an absolute path to this trusted worker and uses a fresh
# working directory. Resolve sibling verifier modules from that same checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engineering.adapters import manufacturing, mutations, native  # noqa: E402
from engineering.adapters.common import (  # noqa: E402
    Record,
    require,
    sha256,
    source_path,
    summary,
    trusted_record,
)

_FREECAD_REVISION = "4fd3bf320d9566a27e60069fc8387448aaa3a094"


def toolchain() -> Record:
    version = App.Version()
    result = {
        "freecad": ".".join(version[:3]),
        "freecad_commit": version[7],
        "occt": Part.OCC_VERSION,
        "python": platform.python_version(),
    }
    require(result == {
        "freecad": "1.1.4", "freecad_commit": _FREECAD_REVISION, "occt": "7.8.1", "python": "3.13.16",
    }, f"Unpinned FreeCAD runtime: {result}")
    return result


def verify(source: Path, policy: Record, mode: str) -> Record:
    checks: dict[str, Record] = {}
    runtime = toolchain()

    def run(check_id: str, function: Any, *args: Any) -> Any:
        try:
            result = function(*args)
        except (OSError, ValueError, RuntimeError, KeyError, AttributeError, TypeError) as error:
            checks[check_id] = {"status": "FAIL", "error": str(error)}
            print(check_id, str(error), file=sys.stderr, flush=True)
            return None
        details = result if isinstance(result, dict) else {}
        checks[check_id] = {"status": "PASS", **details}
        print(check_id, "PASS", flush=True)
        return result

    master = source_path(source, policy["master"])
    before = sha256(master)
    opened = run("CAD-PREFLIGHT", native.preflight, master, policy)
    if opened is None:
        return {**summary(checks), "toolchain": runtime, "master_sha256": before}
    expected, view = opened
    rows = trusted_record(source, policy["census"])
    doc = App.openDocument(str(master))
    try:
        recomputed = run("CAD-RECOMPUTE", native.recompute, doc)
        if recomputed is not None:
            if mode == "native":
                run("CAD-INVENTORY", native.inventory, doc, expected, rows, policy)
                run("CAD-VIEWS", native.placements, doc, rows, view, policy)
                if "archived_views" in policy:
                    run("CAD-ARCHIVED-VIEWS", native.archive_views, source, policy, before)
                run("CAD-DIMENSIONS", native.dimensions, doc, policy)
                run("CAD-FEATURES", native.features, doc, policy)
                run("CAD-INTERFACES", native.clearances, doc, policy)
                no_sweep = policy.get("sweeps_not_applicable")
                if no_sweep is not None:
                    require(isinstance(no_sweep, str) and no_sweep.strip() and not policy["sweeps"],
                            "Invalid sweep applicability policy")
                    checks["CAD-SWEEP"] = {"status": "NOT APPLICABLE", "reason": no_sweep}
                else:
                    run("CAD-SWEEP", native.sweeps, doc, rows, policy)
                if "running_inputs" in policy:
                    run("CAD-RUNNING-SCREEN", native.running_screen, doc, rows, source, policy)
                with TemporaryDirectory(prefix="restore-") as directory:
                    run("CAD-PARAMETERS", native.edits, doc, rows, policy, Path(directory) / "restored.FCStd")
                if "native_mutations" in policy:
                    run("CAD-DEFECTS", mutations.native_cases, doc, rows, view, policy)
            else:
                contract = trusted_record(source, policy["exports"])
                run("MFG-STEP", manufacturing.verify_step, doc, source, policy, rows, contract)
                result = run("MFG-STL", manufacturing.verify_stl, doc, source, policy, rows, contract)
                if result is not None:
                    meshes, exports = result
                    checks["MFG-STL"]["outputs"] = exports
                    run("MFG-3MF", manufacturing.verify_plates, source, policy, contract, meshes)
                    run("MFG-FEATURES", manufacturing.verify_features, doc, source, policy, contract, meshes)
                    if "manufacturing_mutations" in policy:
                        run("MFG-DEFECTS", mutations.manufacturing_cases, doc, source, policy, meshes)
                else:
                    checks["MFG-3MF"] = {"status": "BLOCKED", "reason": "STL verification failed"}
                    checks["MFG-FEATURES"] = {"status": "BLOCKED", "reason": "STL verification failed"}
                not_applicable = policy.get("archived_slice_not_applicable")
                if not_applicable is not None:
                    require(isinstance(not_applicable, str) and not_applicable.strip()
                            and "archived_slice" not in policy, "Invalid archived slicing applicability policy")
                    checks["MFG-ARCHIVED-SLICE"] = {"status": "NOT APPLICABLE", "reason": not_applicable,
                                                   "fresh_slice": "NOT RUN", "physical_trials": "NOT RUN"}
                else:
                    archive = trusted_record(source, policy["archived_slice"])
                    run("MFG-ARCHIVED-SLICE", manufacturing.archived_slice, source, policy, archive, contract)
    finally:
        App.closeDocument(doc.Name)
    require(sha256(master) == before, "Verification changed the native source bytes")
    return {**summary(checks), "toolchain": runtime, "master_sha256": before, "source_unchanged": True}


def main() -> int:
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    mode = request["mode"]
    try:
        if mode == "doctor":
            runtime = toolchain()
            result = {**summary({"FREECAD-RUNTIME": {"status": "PASS"}}), "toolchain": runtime}
        else:
            result = verify(Path(request["source"]), request["policy"], mode)
    except Exception as error:
        state = "BLOCKED" if mode == "doctor" else "FAIL"
        result = summary({f"{mode.upper()}-WORKER": {"status": state, "error": str(error)}})
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return int(result["status"] in {"FAIL", "BLOCKED", "NOT RUN"})


if __name__ == "__main__":
    sys.exit(main())
