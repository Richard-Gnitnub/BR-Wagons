"""Gate the exact SKA release files, then build and read back the ZIP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile, ZIP_DEFLATED


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(test, label):
    if not test:
        raise ValueError(f"Release gate failed: {label}")


def read(root, name):
    return json.loads((root / name).read_text())


def check_presentation(master, input_manifest):
    with ZipFile(master) as native:
        require(native.testzip() is None, "FreeCAD container integrity")
        xml = ElementTree.fromstring(native.read("GuiDocument.xml"))
    providers = {node.get("name"): node for node in xml.iter("ViewProvider")}
    require(xml.find("./Camera") is not None, "saved native camera")
    count = 0
    for row in input_manifest["parts"]:
        part = row["object"]
        if row["group"] == "coupon":
            continue
        for suffix, expected in (("_InPlace", row["assembly"] and row["scene"]), ("_Separated", False)):
            vis = providers[part + suffix].find("./Properties/Property[@name='Visibility']/Bool")
            require(vis is not None and vis.get("value") == str(expected).lower(),
                    f"default FreeCAD visibility {part + suffix}")
            count += 1
    return count


def release_gate(root):
    master = root / "cad/BR_SKA_R01.FCStd"
    master_hash = digest(master)
    parts = read(root, "source/export_inputs.json")
    native_checks = ("native_ska", "native_running_datums", "step_stl_readback", "3mf_readback", "slicer_readback",
                     "fdm_critical_layer_review")
    for name in native_checks:
        result = read(root, "verification/" + name + ".json")
        require(result["status"] == "PASS" and (result.get("native_sha256") or result.get("master_sha256")) == master_hash,
                name + " exact native input")
    native = read(root, "verification/native_ska.json")
    require(native["manifest_sha256"] == digest(root / "source/export_inputs.json"), "exact native manifest")
    require(native["same_geometry_after_save_and_reopen"] and native["same_geometry_after_independent_rebuild"],
            "geometry after reopen and independent regeneration")
    require(native["native_presentation"]["live_gui_reopen"] == "PASS", "live native GUI reopen")
    layers = read(root, "verification/fdm_critical_layer_review.json")
    require(layers["export_manifest_sha256"] == digest(root / "verification/export_manifest.json"),
            "FDM critical layer review binds exact exports")
    export = read(root, "verification/export_manifest.json")
    require(export["status"] == "PASS" and export["native_sha256"] == master_hash, "export generation")
    outputs = {"step": export["step"], "stl": export["stl"], "3mf": export["three_mf"]}
    for extension, rows in outputs.items():
        indexed = {x["file"] for x in rows}
        actual = {p.relative_to(root).as_posix() for p in (root / extension).rglob("*." + extension)}
        require(indexed == actual, extension + " indexed inventory")
        require(all(digest(root / r["file"]) == r["sha256"] for r in rows), extension + " geometry files")
    render = read(root, "renders/render_manifest.json")
    require(render["native_source_sha256"] == master_hash, "renders use exact Native FreeCAD master")
    require(len(render["files"]) == 5 and all(digest(root / "renders" / fn) == h for fn, h in render["files"].items()),
            "five exact CAD renders")
    guide = read(root, "verification/assembly_guide_verification.json")
    require(guide["status"] == "PASS" and all(digest(root / fn) == h for fn, h in guide["sha256"].items()),
            "exact assembly guide")
    running = read(root, "verification/running_verification.json")
    require(running["status"] == "PASS" and running["physical_trials"] == "NOT RUN" and all(c["status"] == "PASS" for c in running["checks"]),
            "running verification and physical trial status")
    require(running["sources"]["SKA"]["native_master_sha256"] == master_hash, "running binds exact SKA master")
    gui_links = check_presentation(master, parts)
    for required in ("README.md", "docs/Digital_Running_Assessment.md", "references/Prototype_Evidence.md",
                     "references/Donor_Conversion.md", "source/SPA_R01_Donor.FCStd", "source/build_ska.py",
                     "verification/physical_running_trials.csv"):
        require((root / required).is_file(), required)
    return {
        "status": "PASS", "scope": "Digital model release",
        "master_sha256": master_hash, "native_camera_and_visible_state": "PASS",
        "checked_gui_link_states": gui_links,
        "native_and_export_readback": dict.fromkeys(native_checks, "PASS"),
        "export_counts": {k: len(v) for k, v in outputs.items()}, "render_count": len(render["files"]),
        "illustrated_guide": "PASS", "digital_running": "PASS", "physical_trials": "NOT RUN",
    }


def selected(root):
    dirs = ("cad", "step", "stl", "3mf", "renders", "docs", "references", "source", "verification")
    files = [root / "README.md"]
    for name in dirs:
        files.extend(x for x in (root / name).rglob("*") if x.is_file() and not
                     any(p.startswith(".") or p == "__pycache__" for p in x.relative_to(root).parts)
                     and x.suffix.lower() not in (".pyc", ".fcbak"))
    return sorted(files)


def package(root, output):
    gates = release_gate(root)
    checks = root / "verification/Release_Verification.json"
    checks.write_text(json.dumps(gates, indent=2) + "\n")
    files = selected(root)
    checksums = root / "SHA256SUMS.txt"
    checksums.write_text("".join(f"{digest(p)}  {p.relative_to(root).as_posix()}\n" for p in files))
    files.append(checksums)
    output.mkdir(parents=True, exist_ok=True)
    archive = output / "BR_SKA_R01_Complete_Project.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=7) as destination:
        for p in sorted(files):
            destination.write(p, arcname=(Path("BR_SKA_R01") / p.relative_to(root)).as_posix())
    with ZipFile(archive) as readback:
        require(readback.testzip() is None, "ZIP container integrity")
        require(len(readback.namelist()) == len(files), "ZIP file count")
        for p in files:
            require(readback.read("BR_SKA_R01/" + p.relative_to(root).as_posix()) == p.read_bytes(),
                    "exact bytes in ZIP for " + p.name)
    sidecar = output / (archive.name + ".sha256")
    sidecar.write_text(f"{digest(archive)}  {archive.name}\n")
    print(f"PASS: {len(files)} packaged files, {archive.stat().st_size} bytes, SHA-256 {digest(archive)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package(args.root.resolve(), args.output.resolve())
