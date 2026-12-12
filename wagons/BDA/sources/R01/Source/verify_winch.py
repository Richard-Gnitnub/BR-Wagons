"""Verify the saved load-winch geometry and twelve linked mounts."""
import hashlib
import json
from pathlib import Path
import sys

import FreeCAD as App

root = Path(sys.argv[1])
master = root / "native" / "BR_BDA_R01.FCStd"
manifest = root / "records" / "native-manifest.json"
doc = App.openDocument(str(master))
try:
    occurrences = json.loads(manifest.read_text())["arrangements"]["assembled"]
    links = [row for row in occurrences if row["id"] == "load_winch"]
    assert len(links) == 12
    fixed = [(row["id"], doc.getObject(row["name"]).Shape) for row in occurrences
             if row["group"] == "fixed" and row["id"] != "load_winch"]
    winches = [(row["name"], doc.getObject(row["name"])) for row in links]
    source = doc.getObject("LoadTensioningWinch")
    assert source.Shape.isValid() and len(source.Shape.Solids) == 1
    records = []
    for name, obj in winches:
        assert obj.LinkedObject == source
        shape = obj.Shape
        zone = shape.BoundBox
        zone.enlarge(1.0)
        seat_distances = []
        clearance = []
        for key, other in fixed:
            if not zone.intersect(other.BoundBox):
                continue
            overlap = shape.common(other).Volume
            assert overlap <= 1e-6, (name, key, overlap)
            gap = shape.distToShape(other)[0]
            if key.startswith("solebar"):
                seat_distances.append(gap)
            else:
                clearance.append(gap)
        assert seat_distances and min(seat_distances) < 1e-6, name
        records.append({
            "occurrence": name,
            "position_mm": list(obj.LinkPlacement.Base),
            "seat_distance_mm": round(min(seat_distances), 6),
            "minimum_other_fixed_clearance_mm": round(min(clearance), 6) if clearance else None,
        })
    assert sum(record["position_mm"][1] > 0 for record in records) == 6
    assert sum(record["position_mm"][1] < 0 for record in records) == 6
    report = {
        "status": "PASS",
        "native_sha256": hashlib.sha256(master.read_bytes()).hexdigest(),
        "source_valid_single_solid": True,
        "positive_volume_threshold_mm3": 0.000001,
        "native_seats": records,
        "physical_fit": "NOT RUN",
    }
    print(json.dumps(report, indent=2))
finally:
    App.closeDocument(doc.Name)
