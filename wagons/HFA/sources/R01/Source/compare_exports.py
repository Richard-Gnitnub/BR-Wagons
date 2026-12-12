"""Compare retained and freshly generated HFA exports from the same native master."""

import argparse
import hashlib
import json
import re
from pathlib import Path


def step_without_save_time(data):
    stamp = rb"(^FILE_NAME\('[^']*',)'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}'"
    normalized, changes = re.subn(stamp, rb"\1'<timestamp>'", data, flags=re.M)
    if changes != 1:
        raise ValueError("Expected one OCC FILE_NAME timestamp")
    return normalized


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("donor_manifest", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master_sha = hashlib.sha256(args.master.read_bytes()).hexdigest()
    artifacts = {file.relative_to(args.reference) for file in (args.reference / "Manufacture").rglob("*") if file.is_file()}
    fresh = {file.relative_to(args.fresh) for file in (args.fresh / "Manufacture").rglob("*") if file.is_file()}
    if artifacts != fresh:
        raise ValueError(f"Changed export inventory: {sorted(artifacts ^ fresh)}")
    for relative in sorted(artifacts):
        before = (args.reference / relative).read_bytes()
        after = (args.fresh / relative).read_bytes()
        if relative.suffix == ".step":
            before, after = step_without_save_time(before), step_without_save_time(after)
        if before != after:
            raise ValueError(f"Manufacturing export differs: {relative}")

    census = Path("Verification/native_census.json")
    census_bytes = (args.reference / census).read_bytes()
    if census_bytes != (args.fresh / census).read_bytes():
        raise ValueError("Manufacturing census differs")
    for folder in (args.reference, args.fresh):
        export_record = json.loads((folder / "Verification" / "export_manifest.json").read_bytes())
        if export_record["native_sha256"] != master_sha:
            raise ValueError("Manufacturing manifest points to a different native master")
        routes = [*export_record["stl"], *export_record["step"], *export_record["three_mf"]]
        if len(routes) != len(artifacts) or {Path(route["file"]) for route in routes} != artifacts:
            raise ValueError(f"Manufacturing manifest inventory differs: {folder}")
        for route in routes:
            path = folder / route["file"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != route["sha256"]:
                raise ValueError(f"Recorded manufacturing hash differs: {path.name}")

    donor = json.loads(args.donor_manifest.read_bytes())["components"]
    new = {row["name"]: row for row in json.loads(census_bytes)}
    for row in donor:
        candidate = new[row["name"]]
        process = "resin" if row["print"] else "bought"
        if (candidate["process"], candidate["orientation"]) != (process, [0, 0, 1, 0]):
            raise ValueError(f"Changed donor print disposition or orientation for {row['name']}")

    report = {
        "status": "PASS",
        "native_sha256": master_sha,
        "model": "HFA",
        "revision": "R01",
        "repeatable_same_master_exports": {
            "file_count": len(artifacts),
            "stl": sum(relative.suffix == ".stl" for relative in artifacts),
            "3mf": sum(relative.suffix == ".3mf" for relative in artifacts),
            "step": sum(relative.suffix == ".step" for relative in artifacts),
            "comparison": "All bytes identical apart from timestamps in STEP FILE_NAME headers",
            "native_census_identical": True,
        },
        "donor_component_manufacturing_routes": {
            "matched_definition_count": len(donor),
            "printable_resin": sum(item["print"] is True for item in donor),
            "bought_references": sum(item["print"] is False for item in donor),
            "all_processes_and_rotations_preserved": True,
        },
        "fresh_slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
