"""Capture reviewed routing for the original empty OTA-C native arrangement."""

import argparse
import json
import sys
from pathlib import Path

import FreeCAD as App

FLAT = [0, 0, 1, 0]


def placement(part):
    """Lay the fitted rails, end frames and narrow uprights on the bed."""
    name = part.Name
    if name.startswith("Solebar") or "SideFurniture" in name:
        return [1, 0, 0, 90 if part.Shape.BoundBox.Center.y > 0 else -90]
    if name in {"FrameMain", "MainFrame", "FixedCarrier", "RockingCarrier"}:
        return [1, 0, 0, 180]
    if name.startswith(("OTAEnd", "EndFrame")):
        return [0, 1, 0, -90 if part.Shape.BoundBox.Center.x > 0 else 90]
    if "Buffer" in name:
        return [0, 1, 0, 90 if part.Shape.BoundBox.Center.x > 0 else -90]
    if name.startswith(("OTAStake", "Stake")):
        return [0, 1, 0, 90]
    return FLAT


def route_group(part):
    name = part.Name.lower()
    structural = ("frame", "solebar", "carrier", "axlebox", "bearing", "floor", "deck")
    return "structure" if any(word in name for word in structural) else "detail"


def review_group(doc, alternatives):
    matches = [obj for name in alternatives if (obj := doc.getObject(name)) is not None]
    if len(matches) != 1:
        raise ValueError(f"Specify exactly one of {', '.join(alternatives)} in the native document")
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    sys.path.insert(0, str(args.repo.resolve()))
    from engineering.adapters import native
    from engineering.adapters.common import require

    doc = App.openDocument(str(args.master.resolve(strict=True)))
    try:
        native.recompute(doc)
        printed = doc.PrintedParts.Group
        bought = doc.BoughtReference.Group
        require(printed and bought, "The native candidate needs printable and bought geometry groups")
        require(not ({part.Name for part in printed} & {part.Name for part in bought}),
                "A bought item was classified for fabrication")
        fitted = review_group(doc, ("Fitted", "FittedView", "Assembled"))
        exploded = review_group(doc, ("Exploded", "ExplodedView"))
        parts = {}
        for part in printed:
            parts[part.Name] = {"process": "fdm", "group": route_group(part), "orientation": placement(part)}
        for part in bought:
            parts[part.Name] = {"process": "bought", "group": "bought-reference"}
        plan = {
            "document_label": doc.Label,
            "assembly_groups": {"fitted": fitted.Name, "exploded": exploded.Name},
            "layout_envelope_mm": [250, 250, 100],
            "meshing": {"angular_deflection_degrees": 5, "linear_deflection_mm": 0.01},
            "parts": parts,
        }
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(plan, indent=2) + "\n")
    finally:
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    main()
