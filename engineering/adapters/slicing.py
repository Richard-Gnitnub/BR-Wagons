"""Run the optional SPA FDM coupon trial on the exact local Bambu runtime."""

import argparse
import json
import math
import shutil
import statistics
import subprocess
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

from engineering.adapters.common import Record, require, sha256, source_path, trusted_record

_APP = "com.bambulab.BambuStudio"
_APP_COMMIT = "150e6d9112efb8e1362bec4ce80753ff3d8031708ab1564916a81c6543b2aed5"
_GNOME = "org.gnome.Platform//51"
_GNOME_COMMIT = "8a9da6c33712e25ca19b00950ae08398bdee6c15a9877caf8090679682cd3817"
_VERSION = "BambuStudio-02.09.02.65"
_PROFILES = {
    "machine": "Bambu Lab X1 Carbon 0.4 nozzle",
    "process": "0.12mm Fine @BBL X1C",
    "filament": "Generic PLA",
}


def _flatpak_info(reference: str, option: str) -> str:
    return subprocess.check_output(["flatpak", "info", "--system", option, reference],
                                   text=True, stderr=subprocess.STDOUT, timeout=15).strip()


def _preset(directory: Path, name: str) -> Record:
    data = json.loads((directory / (name + ".json")).read_text(encoding="utf-8"))
    parent = data.pop("inherits", None)
    options = _preset(directory, parent) if parent else {}
    for fragment in data.pop("include", []):
        additional = json.loads((directory / (fragment + ".json")).read_text(encoding="utf-8"))
        options.update({key: value for key, value in additional.items() if key not in {"type", "name", "from"}})
    return options | data


def _profile_files(work: Path, profiles: Path) -> Record:
    digests = {}
    for kind, name in _PROFILES.items():
        profile = _preset(profiles / kind, name)
        profile.update({"name": name, "from": "User", "inherits": name,
                        "curr_bed_type": "Textured PEI Plate"})
        if kind == "machine":
            profile.update(printer_settings_id=name, extruder_nozzle_diameter="0.4")
        elif kind == "process":
            profile.update(print_settings_id=name, enable_support="0", enable_prime_tower="0")
        else:
            profile.update(inherits="", filament_settings_id=[name], filament_colour=["#888888"])
        path = work / f"{kind}.json"
        path.write_text(json.dumps(profile), encoding="utf-8")
        digests[kind] = sha256(path)
    return digests


def _path_samples(
    start: tuple[float, float], finish: tuple[float, float],
    code: str, move: dict[str, float],
) -> tuple[list[tuple[float, float]], tuple[float, float, float] | None]:
    x, y = start
    nx, ny = finish
    if code == "G1":
        count = max(2, math.ceil(math.dist(start, finish) / 0.02))
        return [(x + (nx-x)*i/count, y + (ny-y)*i/count) for i in range(count+1)], None
    cx, cy = x + move["I"], y + move["J"]
    radius = math.hypot(move["I"], move["J"])
    first, last = math.atan2(y-cy, x-cx), math.atan2(ny-cy, nx-cx)
    angle = (last-first) % math.tau if code == "G3" else -((first-last) % math.tau)
    count = max(2, math.ceil(abs(angle)*radius / 0.02))
    return [
        (cx + radius*math.cos(first + angle*i/count), cy + radius*math.sin(first + angle*i/count))
        for i in range(count+1)
    ], (cx, cy, radius)


def _extrusions(path: Path) -> Iterator[tuple[int, float, float, list[tuple[float, float]],
                                              tuple[float, float, float] | None]]:
    x = y = z = layer = width = 0.0
    active: int | None = None
    absolute_position = True
    relative_extrusion = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("; start printing object, unique label id: "):
            active = int(line.rsplit(": ", 1)[1])
        elif line.startswith("; stop printing object, unique label id: "):
            active = None
        elif line.startswith("; Z_HEIGHT: "):
            layer = float(line.rsplit(": ", 1)[1])
        elif line.startswith("; LINE_WIDTH: "):
            width = float(line.rsplit(": ", 1)[1])
        fields = line.partition(";")[0].split()
        if not fields:
            continue
        command, *words = fields
        if command in {"G90", "G91"}:
            absolute_position = command == "G90"
        elif command in {"M82", "M83"}:
            relative_extrusion = command == "M83"
        if command not in {"G0", "G1", "G2", "G3"}:
            continue
        if not absolute_position:
            require(active is None, "Relative position inside a printed object is unsupported")
            continue
        move = {word[0]: float(word[1:]) for word in words}
        nx, ny, nz = move.get("X", x), move.get("Y", y), move.get("Z", z)
        if active is not None and math.isclose(layer, nz) and move.get("E", 0) > 0 and (nx != x or ny != y):
            require(relative_extrusion and width > 0.0 and command != "G0", "Unrecognised G-code extrusion")
            points, arc = _path_samples((x, y), (nx, ny), command, move)
            yield active, layer, width, points, arc
        x, y, z = nx, ny, nz


def _audit_bores(path: Path, objects: list[Record], coupon_contract: Record) -> list[Record]:
    extrusions: dict[int, list[tuple[float, float, list[tuple[float, float]],
                                     tuple[float, float, float] | None]]] = defaultdict(list)
    for label, layer, width, points, arc in _extrusions(path):
        extrusions[label].append((layer, width, points, arc))
    # This Bambu release uses resource IDs in the result and offset labels in
    # its generated object blocks. Check the entire correspondence first.
    require(extrusions.keys() == {obj["id"] + 3 for obj in objects}, "G-code object coverage differs")
    audited = []
    for obj in objects:
        name = obj["name"]
        if name not in coupon_contract:
            continue
        records = extrusions[obj["id"] + 3]
        candidate_arcs = [arc for _, _, _, arc in records if arc and 1.20 <= arc[2] <= 1.6]
        require(candidate_arcs, f"{name}: printed bore perimeter absent")
        cx = statistics.median(arc[0] for arc in candidate_arcs)
        cy = statistics.median(arc[1] for arc in candidate_arcs)
        box = obj["bbox"]
        require(abs(cx - (box["x"] + box["width"] / 2)) <= 0.05
                and abs(cy - (box["y"] + 0.25)) <= 0.05, f"{name}: G-code bore datum moved")
        clearance: dict[float, float] = {}
        for layer, width, points, _ in records:
            distance = min(math.hypot(x-cx, y-cy) for x, y in points) - width/2
            clearance[layer] = min(clearance.get(layer, math.inf), distance)
        estimate = min(clearance.values())
        # Each point between samples lies within half the sample spacing.
        lower_bound = estimate - 0.01
        require(len(clearance) == 23 and lower_bound >= coupon_contract[name],
                f"{name}: an extrusion obstructs the screened bore or layers are missing")
        audited.append({"coupon": name, "centre_xy_mm": [cx, cy], "layers": len(clearance),
                        "minimum_estimated_open_radius_mm": round(estimate, 5),
                        "sampling_lower_bound_mm": round(lower_bound, 5), "sample_spacing_mm": 0.02})
    require(len(audited) == len(coupon_contract), "A bearing coupon has no verified toolpath")
    return audited


def coupon_slice(source: Path, policy: Record, output: Path) -> Record:
    """Slice the delivered tray, then repeat with disposable arrangement if needed."""
    output.mkdir(parents=True, exist_ok=False)
    try:
        app_commit = _flatpak_info(_APP, "--show-commit")
        platform_commit = _flatpak_info(_GNOME, "--show-commit")
        require((app_commit, platform_commit) == (_APP_COMMIT, _GNOME_COMMIT),
                "Pinned Bambu Studio or GNOME runtime commit unavailable")
        profiles = Path(_flatpak_info(_APP, "--show-location")) / "files/share/BambuStudio/profiles/BBL"
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        return {"status": "BLOCKED", "reason": str(error)}
    spec = policy["fresh_coupon_slice"]
    exports = trusted_record(source, policy["exports"])
    target = source_path(source, spec["tray_path"])
    route = next(row for row in exports["three_mf"] if row["file"] == spec["original_route"])
    tray_hash = sha256(target)
    require(tray_hash == route["sha256"], "Fresh slicing expects original, source-verified tray bytes")
    expected_names = {row["part"] for row in route["parts"]}

    with TemporaryDirectory(prefix="br-wagons-slice-", dir=Path.home() / ".cache") as scratch:
        work = Path(scratch)
        tray = work / "plate.3mf"
        shutil.copyfile(target, tray)
        hashes = _profile_files(work, profiles)
        command = [
            "flatpak", "run", "--system", "--unshare=network", "--nofilesystem=host",
            "--nofilesystem=home", f"--filesystem={work}", "--command=bambu-studio", _APP,
        ]
        version = subprocess.check_output([*command, "--help"], text=True, timeout=30).splitlines()[0]
        require(version.rstrip(":") == _VERSION, "Unexpected executable slicer version")
        trial_results = {}
        for label, arrange in (("delivered_layout", "0"), ("disposable_rearrangement", "1")):
            out = work / label
            out.mkdir()
            process = subprocess.run(
                [*command, "--datadir", str(work/"settings"),
                 "--load-settings", f"{work/'machine.json'};{work/'process.json'}",
                 "--load-filaments", str(work/"filament.json"),
                 "--arrange", arrange, "--orient", "0", "--slice", "1",
                 "--outputdir", str(out), str(tray)],
                capture_output=True, text=True, timeout=180, check=False,
            )
            transcript = process.stdout + process.stderr
            (output / f"{label}.log").write_text(transcript.replace(scratch, "<scratch>"), encoding="utf-8")
            evidence = out / "result.json"
            raw = json.loads(evidence.read_text(encoding="utf-8"))
            shutil.copyfile(evidence, output / f"{label}.json")
            result: Record = {"status": "FAIL", "return_code": raw["return_code"],
                              "message": raw["error_string"], "input_rearranged": arrange == "1"}
            if process.returncode == 0 and raw["return_code"] == 0:
                plate, = raw["sliced_plates"]
                require(not plate["warning_message"] and {row["name"] for row in plate["objects"]} == expected_names,
                        "Fresh slice includes warnings or a different printable inventory")
                toolpath = out / "plate_1.gcode"
                result.update(status="PASS", toolpath_sha256=sha256(toolpath), output_bytes=toolpath.stat().st_size,
                              feature_readback=_audit_bores(toolpath, plate["objects"], spec["bore_clear_radius_mm"]))
            trial_results[label] = result
            if label == "delivered_layout" and result["status"] == "PASS":
                break
    return {"status": trial_results["delivered_layout"]["status"], "evidence_type": "fresh experimental FDM slice",
            "slicer": _VERSION, "app_commit": app_commit, "platform_commit": platform_commit,
            "profiles": _PROFILES, "profile_hashes": hashes, "original_tray_sha256": tray_hash,
            "tests": trial_results, "physical_trials": "NOT RUN"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    try:
        policy = json.loads(options.policy.read_text(encoding="utf-8"))
        result = coupon_slice(options.source, policy, options.output)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "FAIL", "reason": str(error)}))
        return 1
    (options.output / "fresh-slice.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
