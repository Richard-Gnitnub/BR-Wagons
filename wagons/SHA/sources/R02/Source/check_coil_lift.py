"""Screen vertical motion of each SHA model coil against the other native solids."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App

LIFT_STOPS_MM = (0, 0.5, 1, 2, 3, 5, 7, 10, 15)
OVERLAP_LIMIT_MM3 = 1e-5


def sha256(path):
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def lift_clearance(doc, rows):
    bodies = {
        row["name"]: doc.getObject(row["name"]).Shape
        for row in rows if row["group"] not in {"coupon", "markings"}
    }
    samples = {}
    for index in range(1, 4):
        coil_name = f"Coil{index}"
        holder = f"Spigot{index}"
        radial_gap = doc.getObject(f"SHA_CoilEye{index}").Radius.Value - doc.getObject(f"SHA_Boss{index}").Radius.Value
        if abs(radial_gap - 0.25) > 1e-5:
            raise ValueError(f"{coil_name} to {holder} radial gap differs: {radial_gap} mm")
        stops = []
        for distance in LIFT_STOPS_MM:
            coil = bodies[coil_name].copy()
            coil.translate(App.Vector(0, 0, distance))
            nearest_candidates = (body for name, body in bodies.items() if name != coil_name
                                  and coil.BoundBox.intersect(body.BoundBox))
            overlap = max((coil.common(body).Volume for body in nearest_candidates), default=0.0)
            if overlap > OVERLAP_LIMIT_MM3:
                raise ValueError(f"{coil_name} overlaps an installed part by {overlap} mm³ at {distance} mm lift")
            stops.append({"lift_mm": distance, "maximum_overlap_mm3": overlap})
        samples[coil_name] = {"locator": holder, "nominal_radial_gap_mm": radial_gap, "stops": stops}
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("census", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master_hash = sha256(args.master)
    rows = json.loads(args.census.read_text(encoding="utf-8"))
    doc = App.openDocument(str(args.master.resolve(strict=True)))
    try:
        doc.recompute()
        samples = lift_clearance(doc, rows)
    finally:
        App.closeDocument(doc.Name)
    if sha256(args.master) != master_hash:
        raise ValueError("Lift screening changed the retained native master")
    report = {
        "status": "PASS",
        "master_sha256": master_hash,
        "census_sha256": sha256(args.census),
        "scope": "Each coil lifted vertically from the loaded wagon with the other two coils seated.",
        "samples": samples,
        "physical_lift_and_retention": "NOT RUN",
    }
    with args.report.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2)
        target.write("\n")


if __name__ == "__main__":
    main()
