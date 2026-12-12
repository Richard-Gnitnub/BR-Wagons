#!/usr/bin/env python3
"""Check delivered 3MF files in Bambu Studio. Scratch toolpaths stay outside the package."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PRESETS = {
    "machine": ("Bambu Lab X1 Carbon 0.2 nozzle", "printer_settings_id"),
    "process": ("0.08mm Standard @BBL X1C 0.2 nozzle", "print_settings_id"),
    "filament": ("Generic PETG HF @BBL X1C 0.2 nozzle", "filament_settings_id"),
}


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def flatten(path, stem, inherited=()):
    if stem in inherited:
        raise ValueError("Cycle in profile " + stem)
    profile = json.loads((path / (stem + ".json")).read_text())
    if parent := profile.get("inherits"):
        return {**flatten(path, parent, inherited + (stem,)), **profile}
    return profile


def check_import(exe, layout, expected, work):
    result = subprocess.run([exe, "--datadir", str(work/"datadir"), "--debug", "2", "--info", str(layout)],
                            cwd=work, capture_output=True, text=True, timeout=120)
    count = result.stdout.count("number_of_facets =")
    solids = result.stdout.count("manifold = yes")
    return {
        "file": layout.name, "sha256": digest(layout), "geometry_instances": count,
        "manifold_instances": solids, "expected_instances": expected,
        "status": "PASS" if result.returncode == 0 and count == expected == solids else "FAIL",
    }


def slice_plate(exe, work, layout, profiles, use_supports):
    output = work / (layout.stem + ("-supported" if use_supports else "-stock"))
    output.mkdir()
    files = []
    for kind, (name, id_field) in PRESETS.items():
        data = flatten(profiles/kind, name)
        staged = name + " BAA diagnostic"
        data.update({"name": staged, "inherits": name, "from": "User", "instantiation": "true"})
        data[id_field] = [staged] if kind == "filament" else staged
        if kind in ("machine", "process"):
            data["curr_bed_type"] = "Textured PEI Plate"
        if kind == "process" and use_supports:
            data.update({"enable_support": "1", "support_type": "tree(auto)",
                         "support_on_build_plate_only": "1", "enable_prime_tower": "0"})
        out = output/(kind + ".json")
        out.write_text(json.dumps(data))
        files.append(out)
    command = [
        exe, "--datadir", str(work/"datadir"), "--debug", "2", "--arrange", "0", "--orient", "0",
        "--load-settings", str(files[0]) + ";" + str(files[1]), "--load-filaments", str(files[2]),
        "--slice", "0", "--outputdir", str(output), str(layout),
    ]
    process = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=120)
    mixed_log = process.stdout + "\n" + process.stderr
    result_file = output / "result.json"
    result = json.loads(result_file.read_text()) if result_file.is_file() else {}
    warnings = re.findall(r"NON_CRITICAL slicing warnings: ([^\n]+)", mixed_log)
    toolpath = output/"plate_1.gcode"
    exact_settings = abs(result.get("layer_height", 0) - .08) < 1e-5
    success = process.returncode == 0 and result.get("return_code") == 0 and toolpath.is_file() and exact_settings
    if toolpath.is_file():
        gcode_size = toolpath.stat().st_size
        content = toolpath.read_text(errors="replace")
        movable_extrusions = sum(1 for line in content.splitlines() if line.startswith("G1 ") and " E" in line)
    else:
        gcode_size = 0
        movable_extrusions = 0
    return {
        "file": layout.name, "sha256": digest(layout), "status": "PASS" if success else "FAIL",
        "support_enabled": use_supports, "profile_sha256": {path.stem:digest(path) for path in files},
        "diagnostic_toolpath_bytes": gcode_size, "g1_moves_with_extrusion_word": movable_extrusions,
        "reported_layer_height_mm": result.get("layer_height"), "return_code": result.get("return_code"),
        "reported_status": result.get("error_string"), "surface_warnings": warnings,
        "internal_clipping_diagnostic_count": mixed_log.count("FillFloatingConcentric.cpp"),
        "missing_optional_resources_reported": "/app/share/BambuStudio" in mixed_log,
        "layer_visual_preview": "NOT RUN", "physical_trial": "NOT RUN",
    }


def runs(exe, profiles, root):
    work_dir = Path(tempfile.mkdtemp(prefix="baa-bambu-diagnostic-"))
    try:
        return check(exe, profiles, root, work_dir)
    finally:
        import shutil
        shutil.rmtree(work_dir)


def check(exe, profiles, root, work):
    with zipfile.ZipFile(root/"native/BR_BAA_R01.FCStd") as model_zip:
        if model_zip.testzip():
            raise ValueError("Native archive is corrupt")
    source = json.loads((root/"records/export_verification.json").read_text())
    help_result = subprocess.run([exe, "--help"], cwd=work, capture_output=True, text=True, timeout=20)
    version = next((s for s in (help_result.stdout + help_result.stderr).splitlines() if s.startswith("BambuStudio-")), "")
    imports = []
    slices = []
    for entry in source["geometry_3MF"]:
        layout = root/"exports"/"3mf"/entry["file"]
        imports.append(check_import(exe, layout, len(entry["objects"]), work))
        if entry["process"] == "FDM":
            first = slice_plate(exe, work, layout, profiles, False)
            slices.append(first)
            if first["status"] == "PASS" and first["surface_warnings"]:
                slices.append(slice_plate(exe, work, layout, profiles, True))
    report = {
        "version": version, "imports": imports, "fdm_slices": slices,
        "layout_placement": "Preserved. Auto-arrange and auto-orient disabled.",
        "machine": PRESETS["machine"][0], "process": PRESETS["process"][0], "filament": PRESETS["filament"][0],
        "build_surface": "Textured PEI Plate, diagnostic assumption",
        "resin_slicing": "NOT RUN", "physical_print": "NOT RUN",
        "scope": "Geometry imports and diagnostic toolpath generation only. Inspect supports, thin features and actual layers in the intended slicer before printing.",
    }
    (root/"records/independent_slicer_verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"imports": [(r["file"], r["status"]) for r in imports],
                      "fdm_slices": [(r["status"], r["support_enabled"], len(r["surface_warnings"])) for r in slices]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=ROOT, type=Path)
    parser.add_argument("--bambu", default="bambu-studio")
    parser.add_argument("--profiles", type=Path, required=True, help="Path to the BBL preset directory")
    args = parser.parse_args()
    runs(args.bambu, args.profiles.resolve(), args.root.resolve())
