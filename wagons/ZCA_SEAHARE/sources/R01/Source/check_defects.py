"""Prove the new Seahare controls reject isolated geometry defects in memory."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_feature(doc, name, property_name, replacement, witness):
    feature = doc.getObject(name)
    expected = {field: expression for field, expression in feature.ExpressionEngine}[property_name]
    part = doc.FixedSideL
    point = App.Vector(*witness)
    require(part.Shape.isInside(point, 1e-6, False), f"{name}: nominal material witness missing")
    try:
        feature.setExpression(property_name, replacement)
        doc.recompute()
        require(part.Shape.isValid() and len(part.Shape.Solids) == 1, f"{name}: invalid defect geometry")
        require(not part.Shape.isInside(point, 1e-6, False), f"{name}: geometry probe did not detect defect")
    finally:
        feature.setExpression(property_name, expected)
        doc.recompute()
    require(part.Shape.isInside(point, 1e-6, False), f"{name}: nominal material not restored")
    return {"feature": name, "property": property_name, "scratch_expression": replacement,
            "witness_mm": witness, "CAD-FEATURES": "defect detected"}


def check_overlap(doc):
    part, deck = doc.FixedSideL, doc.DeckSolebarAssembly
    nominal = part.Placement
    try:
        part.Placement = App.Placement(nominal.Base + App.Vector(0, 0.35, 0), nominal.Rotation)
        doc.recompute()
        volume = part.Shape.common(deck.Shape).Volume
        require(volume > 1e-4, "Side shift did not violate the deck interface")
    finally:
        part.Placement = nominal
        doc.recompute()
    require(part.Shape.common(deck.Shape).Volume < 1e-8, "Nominal deck fit was not restored")
    return {"part": part.Name, "misplacement_mm": [0, 0.35, 0], "deck_overlap_mm3": volume,
            "CAD-INTERFACES": "defect detected"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master = args.master.resolve()
    original = digest(master)
    doc = App.openDocument(str(master))
    try:
        doc.recompute()
        defects = {
            "reopened form seam": check_feature(doc, "SeamWebL0", "Height", "0.65 mm", (-19.88, -16.38, 20.9)),
            "lowered cap": check_feature(doc, "SideCapL", "Height", "0.06 mm", (0, -17.02, 25.17)),
            "inboard side shift": check_overlap(doc),
        }
    finally:
        App.closeDocument(doc.Name)
    require(digest(master) == original, "Canonical master changed during scratch verification")
    result = {"status": "PASS", "native_master_sha256": original, "runtime": list(App.Version()), "defects": defects}
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
