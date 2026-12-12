#!/usr/bin/env python3
"""Package the completed project without changing native geometry or reports.

Review and finalise engineering reports before invoking. Temporary caches,
automatic FreeCAD backups and PDF review raster pages are deliberately omitted.
Source, tested snapshots, raw failed diagnostics and all final exports remain.
The manifest describes each packaged file except the manifest itself. Actual
ZIP readback is performed by the independent verify_package module.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
from verify_package import verify_root, verify_zip


def include(path, root):
    relative = path.relative_to(root)
    if not path.is_file() or path.is_symlink():
        return False
    if any(part in ("__pycache__", ".git", "guide_review", "work") for part in relative.parts):
        return False
    if path.name == "SHA256SUMS.txt" and len(relative.parts) == 1:
        return False
    if path.suffix in (".pyc", ".FCBak", ".FCStd1", ".tmp"):
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.root.resolve(), args.output_dir.resolve()
    if output == root or root in output.parents:
        raise ValueError("Output directory must be outside the project")
    required = ["BR_Plasmor_OBA_R01.FCStd", "BR_Plasmor_OBA_R01_Construction_and_Verification.pdf",
                "README.txt", "REPRODUCTION_AND_VERIFICATION.txt",
                "records/release_acceptance.json", "records/visual_review_final.json",
                "records/donor_preservation_final.json", "reports/package_content_audit.json",
                "reports/guide_visual_review.json"]
    missing = [f for f in required if not (root / f).is_file()]
    if missing:
        raise ValueError("Missing release evidence: " + ", ".join(missing))
    acceptance = json.loads((root / 'records/release_acceptance.json').read_text())
    if acceptance.get('evidence_index_status') != 'PASS':
        raise ValueError('Release evidence index is incomplete or failed; retain its exact statuses.')
    current_native = hashlib.sha256((root / 'BR_Plasmor_OBA_R01.FCStd').read_bytes()).hexdigest()
    if acceptance.get('delivered_native_sha256') != current_native:
        raise ValueError('Native master changed after final evidence collation')
    visual = json.loads((root / 'reports/guide_visual_review.json').read_text())
    current_pdf = hashlib.sha256((root / 'BR_Plasmor_OBA_R01_Construction_and_Verification.pdf').read_bytes()).hexdigest()
    if visual.get('status') != 'PASS' or visual.get('pdf_sha256') != current_pdf or visual.get('native_sha256') != current_native:
        raise ValueError('Illustrated guide is not bound to the final reviewed PDF/native bytes')
    output.mkdir(parents=True, exist_ok=True)
    paths = sorted((p for p in root.rglob("*") if include(p, root)),
                   key=lambda p: p.relative_to(root).as_posix())
    lines = [hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.relative_to(root).as_posix()
             for path in paths]
    manifest = root / "SHA256SUMS.txt"
    manifest.write_text("\n".join(lines) + "\n")
    check = verify_root(root)
    if check["status"] != "PASS":
        raise RuntimeError("Extracted file verification failed")
    archive_path = output / "BR_Plasmor_OBA_R01_Complete_Pack.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in paths + [manifest]:
            archive.write(path, root.name + "/" + path.relative_to(root).as_posix())
    result = verify_zip(archive_path)
    report = output / "BR_Plasmor_OBA_R01_Package_Verification.json"
    report.write_text(json.dumps(result, indent=2) + "\n")
    if result["status"] != "PASS":
        raise RuntimeError("Actual ZIP readback failed; inspect " + str(report))
    checksum = archive_path.with_suffix(archive_path.suffix + ".sha256")
    checksum.write_text(result["zip_sha256"] + "  " + archive_path.name + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "files"}, indent=2))


if __name__ == "__main__":
    main()
