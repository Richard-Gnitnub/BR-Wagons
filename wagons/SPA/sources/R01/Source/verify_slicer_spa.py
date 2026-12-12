#!/usr/bin/env python3
"""Read every released 3MF and perform one disposable FDM slice in PrusaSlicer."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
TRIAL = ["--nozzle-diameter","0.4","--layer-height","0.12","--first-layer-height","0.20",
         "--perimeters","2","--fill-density","20%"]
COUPON = "CouponBearing1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def result(command):
    completed = subprocess.run(command, capture_output=True, text=True, timeout=90)
    return completed.returncode, completed.stdout, completed.stderr


def run(root, executable):
    manifest = json.loads((root/"records"/"export_manifest.json").read_text())
    cli = [sys.executable,str(executable)] if executable.suffix == ".py" else [str(executable)]
    code, info, err = result(cli + ["--help"])
    version = next((line for line in info.splitlines() if line.startswith("PrusaSlicer-")),"Unknown")
    checks = []
    for package in manifest["three_mf"]:
        path = root / package["file"]
        code, report, err = result(cli + ["--info",str(path)])
        facets = re.findall(r"^number_of_facets\s*=\s*(\d+)\s*$",report,re.MULTILINE)
        manifold = re.findall(r"^manifold\s*=\s*(\w+)\s*$",report,re.MULTILINE)
        connected = re.findall(r"^number_of_parts\s*=\s*(\d+)\s*$",report,re.MULTILINE)
        volumes = re.findall(r"^volume\s*=\s*([-+\d.]+)\s*$",report,re.MULTILINE)
        expected = len(package["parts"])
        passed = (code==0 and not err.strip() and digest(path)==package["sha256"] and
                  len(facets)==len(manifold)==len(connected)==len(volumes)==expected and
                  all(flag=="yes" for flag in manifold) and all(n=="1" for n in connected) and
                  all(int(n)>0 for n in facets) and all(float(n)>0 for n in volumes))
        checks.append(dict(file=package["file"],status="PASS" if passed else "FAIL",sha256=digest(path),
                           expected_objects=expected,readback_objects=len(facets),triangles=[int(n) for n in facets],
                           manifold=manifold,warnings=err.strip(),returncode=code))

    coupon = next(item for item in manifest["stl"] if item["part"]==COUPON)
    path = root/coupon["file"]
    with tempfile.TemporaryDirectory(prefix="spa-prusa-") as temp:
        output = Path(temp)/"coupon.gcode"
        code, report, err = result(cli + TRIAL + ["--export-gcode","--output",str(output),str(path)])
        toolpath = output.read_text() if output.is_file() else ""
        layers = [float(z) for z in re.findall(r"^;Z:([\d.]+)$",toolpath,re.MULTILINE)]
        slice_ok = (code==0 and not err.strip() and digest(path)==coupon["sha256"] and
                    len(layers)>0 and ";TYPE:Perimeter" in toolpath and ";TYPE:External perimeter" in toolpath)
        trial = dict(file=coupon["file"],sha256=digest(path),status="PASS" if slice_ok else "FAIL",
                     command_options=TRIAL,layer_count=len(layers),first_layer_and_last_z_mm=layers[::max(1,len(layers)-1)],
                     warnings=err.strip(),returncode=code,
                     diagnostics=report.replace(temp,"<temporary trial folder>").strip().splitlines())
    approved = trial["status"]=="PASS" and all(check["status"]=="PASS" for check in checks)
    return dict(status="PASS" if approved else "FAIL",native_sha256=manifest["native_sha256"],
                engine=version,package_info=checks,fdm_trial=trial,
                scope="Geometry import and a generic coupon toolpath only. No machine G-code retained.",
                bambu_studio="NOT RUN",resin_exposure_and_supports="NOT RUN",physical_trials="NOT RUN")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=PROJECT)
    parser.add_argument("--slicer",type=Path,required=True)
    args = parser.parse_args()
    evidence=run(args.root,args.slicer)
    (args.root/"records"/"slicer_readback.json").write_text(json.dumps(evidence,indent=2)+"\n")
    print(json.dumps(dict(status=evidence["status"],slicer=evidence["engine"],
                          tray_count=len(evidence["package_info"]),trial=evidence["fdm_trial"],
                          failures=[check for check in evidence["package_info"] if check["status"]=="FAIL"]),indent=2))
    return 0 if evidence["status"]=="PASS" else 1


if __name__=="__main__":
    raise SystemExit(main())
