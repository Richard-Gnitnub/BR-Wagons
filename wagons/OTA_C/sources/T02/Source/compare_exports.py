"""Check deterministic OTA 112380 manufacturing output from independent runs."""

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_step_write_time(data):
    stamp = rb"(^FILE_NAME\('[^']*',)'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}'"
    normalized, changes = re.subn(stamp, rb"\1'<timestamp>'", data, flags=re.M)
    if changes != 1:
        raise ValueError("Expected one timestamp in the OCC STEP header")
    return normalized


def inventory(folder):
    return {path.relative_to(folder) for path in (folder / "Manufacture").rglob("*") if path.is_file()}


def checked_manifest(folder, master_digest, files):
    manifest = json.loads((folder / "Verification/export_manifest.json").read_bytes())
    if manifest["native_sha256"] != master_digest:
        raise ValueError(f"{folder}: export manifest points to a different native master")
    routes = [*manifest["stl"], *manifest["step"], *manifest["three_mf"]]
    if len(routes) != len(files) or {Path(route["file"]) for route in routes} != files:
        raise ValueError(f"{folder}: export manifest inventory differs")
    for route in routes:
        path = folder / route["file"]
        if sha256(path) != route["sha256"]:
            raise ValueError(f"{path}: recorded manufacturing hash differs")
    for step in manifest["step"]:
        del step["sha256"]
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master_digest = sha256(args.master)
    files = inventory(args.reference)
    replay_files = inventory(args.fresh)
    if not files or files != replay_files:
        raise ValueError(f"Changed or empty export inventory: {sorted(files ^ replay_files)}")
    for path in sorted(files):
        original = (args.reference / path).read_bytes()
        repeated = (args.fresh / path).read_bytes()
        if path.suffix == ".step":
            original = strip_step_write_time(original)
            repeated = strip_step_write_time(repeated)
        if original != repeated:
            raise ValueError(f"Manufacturing export differs: {path}")

    census = Path("Verification/native_census.json")
    if (args.reference / census).read_bytes() != (args.fresh / census).read_bytes():
        raise ValueError("Manufacturing census differs")
    reference_manifest = checked_manifest(args.reference, master_digest, files)
    if reference_manifest != checked_manifest(args.fresh, master_digest, files):
        raise ValueError("Export route metadata differs")

    report = {
        "status": "PASS",
        "native_sha256": master_digest,
        "model": "OTA_C",
        "revision": args.master.stem.rsplit("_", 1)[-1],
        "repeatable_same_master_exports": {
            "file_count": len(files),
            "stl": sum(path.suffix == ".stl" for path in files),
            "3mf": sum(path.suffix == ".3mf" for path in files),
            "step": sum(path.suffix == ".step" for path in files),
            "comparison": "All bytes identical apart from timestamps in STEP FILE_NAME headers",
            "native_census_identical": True,
            "route_metadata_identical_except_step_hashes": True,
        },
        "fresh_slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
