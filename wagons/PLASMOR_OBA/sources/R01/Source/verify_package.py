#!/usr/bin/env python3
"""Verify the delivered SHA-256 manifest using the Python standard library.

Use --root /path/to/extracted/BR_Plasmor_OBA_R01, or --zip /path/to/package.zip.
This checks transport/content identity only. It does not establish CAD,
historical or physical acceptance. A manifest intentionally cannot hash itself.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse_manifest(text):
    records = []
    names = set()
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        expected, name = line.split("  ", 1)
        relative = PurePosixPath(name)
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            raise ValueError(f"Invalid digest on line {number}")
        if relative.is_absolute() or ".." in relative.parts or name in names:
            raise ValueError(f"Unsafe or duplicate manifest path: {name}")
        names.add(name)
        records.append((expected, name))
    if not records:
        raise ValueError("Manifest is empty")
    return records


def verify_root(root):
    root = Path(root).resolve()
    records = parse_manifest((root / "SHA256SUMS.txt").read_text())
    results = []
    for expected, name in records:
        path = root / name
        actual = digest(path.read_bytes()) if path.is_file() else None
        results.append({"path": name, "expected_sha256": expected,
                        "actual_sha256": actual,
                        "status": "PASS" if actual == expected else "FAIL"})
    return {"status": "PASS" if all(r["status"] == "PASS" for r in results) else "FAIL",
            "method": "Actual extracted bytes compared with every SHA256SUMS.txt entry.",
            "root": str(root), "checked_files": len(results), "files": results,
            "scope": "File integrity only; no engineering acceptance implied."}


def verify_zip(path):
    path = Path(path).resolve()
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate ZIP members")
        candidates = [n for n in names if PurePosixPath(n).name == "SHA256SUMS.txt"
                      and len(PurePosixPath(n).parts) == 2]
        if len(candidates) != 1:
            raise ValueError("Exactly one top-level project SHA256SUMS.txt is required")
        manifest_name = candidates[0]
        prefix = manifest_name.rsplit("/", 1)[0] + "/"
        records = parse_manifest(archive.read(manifest_name).decode())
        results = []
        for expected, name in records:
            member = prefix + name
            actual = digest(archive.read(member)) if member in names else None
            results.append({"path": name, "expected_sha256": expected,
                            "actual_sha256": actual,
                            "status": "PASS" if actual == expected else "FAIL"})
        expected_names = {prefix + name for _, name in records} | {manifest_name}
        unlisted = sorted(set(names) - expected_names)
        missing = sorted(expected_names - set(names))
        bad_crc = archive.testzip()
    passed = all(r["status"] == "PASS" for r in results) and not unlisted and not missing and bad_crc is None
    return {"status": "PASS" if passed else "FAIL", "zip": str(path),
            "zip_sha256": digest(path.read_bytes()), "zip_size_bytes": path.stat().st_size,
            "checked_files": len(results), "members": len(names),
            "unlisted_members": unlisted, "missing_members": missing,
            "first_bad_crc_member": bad_crc, "files": results,
            "scope": "Every actual ZIP member checked; identity/transport only."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = verify_zip(args.zip) if args.zip else verify_root(args.root)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "files"}, indent=2))
    return 0 if result["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
