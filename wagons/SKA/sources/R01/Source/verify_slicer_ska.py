#!/usr/bin/env python3
"""Read released 3MFs in Bambu Studio and slice FDM layouts with an X1C preset."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


PROJECT = Path(__file__).resolve().parents[1]
PROFILES = Path("/var/lib/flatpak/app/com.bambulab.BambuStudio/current/active/files/share/BambuStudio/profiles/BBL")
PRESETS = {
    "machine": ("Bambu Lab X1 Carbon 0.2 nozzle", "printer_settings_id"),
    "process": ("0.08mm Standard @BBL X1C 0.2 nozzle", "print_settings_id"),
    "filament": ("Generic PETG HF @BBL X1C 0.2 nozzle", "filament_settings_id"),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flatten(folder, name, trail=()):
    if name in trail:
        raise ValueError(f"Cyclic preset inheritance: {name}")
    preset = json.loads((folder / (name + ".json")).read_text())
    parent = preset.get("inherits")
    return flatten(folder, parent, trail + (name,)) | preset if parent else preset


def run(command, work, timeout=90):
    return subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=timeout)


def inspect(cli, work, path, expected):
    result = run(cli + ["--info", str(path)], work)
    fields = dict()
    for key in ("number_of_facets", "manifold", "number_of_parts", "volume"):
        fields[key] = re.findall(rf"^{key}\s*=\s*(\S+)\s*$", result.stdout, re.MULTILINE)
    counts = [int(raw) for raw in fields["number_of_facets"]]
    actual_hash = digest(path)
    count = len(expected["parts"])
    good = (result.returncode == 0 and actual_hash == expected["sha256"]
            and all(len(values) == count for values in fields.values())
            and all(value > 0 for value in counts) and all(flag == "yes" for flag in fields["manifold"])
            and all(int(v) == 1 for v in fields["number_of_parts"]) and all(float(v) > 0 for v in fields["volume"]))
    return {"status": "PASS" if good else "FAIL", "file": expected["file"], "sha256": actual_hash,
            "objects": len(counts), "expected": count, "triangles": counts,
            "manifold": fields["manifold"], "return_code": result.returncode,
            "optional_resource_warning": "/app/share/BambuStudio" in result.stdout + result.stderr}


def setup_presets(profiles, output, supports):
    files = []
    for group, (name, index_field) in PRESETS.items():
        preset = flatten(profiles / group, name)
        staged = name + " SKA diagnostic"
        settings_id = [staged] if group == "filament" else staged
        preset.update({"name": staged, "inherits": name, "from": "User", "instantiation": "true", index_field: settings_id})
        if group in {"machine", "process"}:
            preset["curr_bed_type"] = "Textured PEI Plate"
        if group == "process" and supports:
            preset.update({"enable_support": "1", "support_type": "tree(auto)",
                           "support_on_build_plate_only": "1", "enable_prime_tower": "0"})
        path = output / (group + ".json")
        path.write_text(json.dumps(preset))
        files.append(path)
    return files


def slice_plate(cli, work, path, expected, profiles, supports):
    output = work / f"{path.stem}-{'supports' if supports else 'stock'}"
    output.mkdir()
    machine, process, filament = setup_presets(profiles, output, supports)
    command = cli + ["--arrange", "0", "--orient", "0", "--load-settings", f"{machine};{process}",
                     "--load-filaments", str(filament), "--slice", "0", "--outputdir", str(output), str(path)]
    completed = run(command, work, timeout=120)
    messages = completed.stdout + "\n" + completed.stderr
    result_path = output / "result.json"
    result = json.loads(result_path.read_text()) if result_path.is_file() else {}
    warnings = set(re.findall(r"NON_CRITICAL slicing warnings: ([^\n]+)", messages))
    warnings.update(row["warning_message"] for row in result.get("sliced_plates", []) if row.get("warning_message"))
    toolpath = output / "plate_1.gcode"
    lines = toolpath.read_text(errors="replace") if toolpath.is_file() else ""
    extrusions = sum(1 for line in lines.splitlines() if line.startswith("G1 ") and " E" in line)
    sliced = len(set(re.findall(r"; start printing object, unique label id: (\d+)", lines)))
    height = result.get("layer_height", 0)
    count = len(expected["parts"])
    good = (completed.returncode == 0 and result.get("return_code") == 0 and abs(height - 0.08) <= 1e-5
            and extrusions > 0 and count == sliced)
    return {"status": "PASS" if good else "FAIL", "file": expected["file"], "sha256": digest(path),
            "supports": supports, "reported_layer_height_mm": height, "objects": sliced, "expected_objects": count,
            "extrusion_moves": extrusions, "support_paths_found": "; FEATURE: Support" in lines,
            "return_code": result.get("return_code", completed.returncode), "reported_status": result.get("error_string"),
            "surface_warnings": sorted(warnings),
            "optional_resource_warning": "/app/share/BambuStudio" in messages,
            "profile_sha256": {file.stem: digest(file) for file in (machine, process, filament)}}


def verify(root, exe, profiles, work):
    export_manifest = root / "verification" / "export_manifest.json"
    index = json.loads(export_manifest.read_text())
    complete = run(["bash", str(exe), "--help"], work, timeout=20)
    version = next((line for line in complete.stdout.splitlines() if line.startswith("BambuStudio-")), "Unknown")
    cli = ["bash", str(exe), "--datadir", str(work / "datadir"), "--debug", "2"]
    imports, slices = [], []
    layouts = index["three_mf"]
    for row in layouts:
        path = root / row["file"]
        imports.append(inspect(cli, work, path, row))
        if row["material"] != "fdm":
            continue
        stock = slice_plate(cli, work, path, row, profiles, supports=False)
        slices.append(stock)
        if stock["status"] != "PASS" or stock["surface_warnings"]:
            slices.append(slice_plate(cli, work, path, row, profiles, supports=True))
    expected_fdm = {row["file"] for row in layouts if row["material"] == "fdm"}
    slices_passed = {row["file"] for row in slices if row["status"] == "PASS"}
    slices_clear = {row["file"] for row in slices if row["status"] == "PASS" and not row["surface_warnings"]}
    good = bool(imports) and all(row["status"] == "PASS" for row in imports) and expected_fdm == slices_passed
    status = ("PASS" if slices_clear == expected_fdm else "PASS_WITH_WARNINGS") if good else "FAIL"
    return {"status": status, "slicer": version, "native_sha256": index["native_sha256"],
            "export_manifest_sha256": digest(export_manifest), "geometry_only_3mf_imports": imports,
            "fdm_diagnostics": slices, "presets": {kind: values[0] for kind, values in PRESETS.items()},
            "placement": "Released layout preserved by disabling auto-arrange and auto-orient.",
            "resin_slicing": "NOT RUN", "physical_print": "NOT RUN", "visual_layer_review": "NOT RUN"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT)
    parser.add_argument("--bambu", type=Path, default=PROJECT / "source" / "run_bambu.sh", help="Bambu CLI shell wrapper")
    parser.add_argument("--profiles", type=Path, default=PROFILES)
    args = parser.parse_args()
    root = args.root.resolve()
    with tempfile.TemporaryDirectory(prefix="br-ska-slicer-") as scratch:
        result = verify(root, args.bambu.resolve(), args.profiles.resolve(), Path(scratch))
    (root / "verification" / "slicer_readback.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "slicer": result["slicer"],
                      "imports": len(result["geometry_only_3mf_imports"]), "fdm": result["fdm_diagnostics"]}, indent=2))
    return int(result["status"] == "FAIL")


if __name__ == "__main__":
    raise SystemExit(main())
