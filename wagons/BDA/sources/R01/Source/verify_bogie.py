"""Independent nominal interface and native edit smoke test in installed FreeCAD."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

import FreeCAD as App
import Part

native_path = sys.argv[1]
with open(native_path, "rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
doc = App.openDocument(native_path)
doc.recompute()

def item(name):
    shape = doc.getObject(name).Shape
    if shape.isNull() or not shape.isValid() or len(shape.Solids) != 1:
        raise AssertionError(f"{name} is not a valid single native solid")
    return shape

def clearance(first, second):
    a, b = item(first), item(second)
    overlap = a.common(b).Volume
    distance = a.distToShape(b)[0]
    if overlap > .00001:
        raise AssertionError((first, second, overlap))
    return round(distance, 6)

checks = {
    "status": "PASS",
    "freecad_version": ".".join(App.Version()[:3]),
    "native_sha256": digest,
    "verification_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "nominal_fit": {},
    "native_roundtrip": {},
    "physical_trials": "NOT RUN",
}
for axle in ("A", "B"):
    checks["nominal_fit"][f"Axle_{axle}_brake_clip_mm"] = clearance("Y25Wheelset" + axle, "Y25Brake" + axle)
    for side in ("L", "R"):
        checks["nominal_fit"][f"Axle_{axle}_{side}_bearing_cone_mm"] = clearance("Y25Wheelset" + axle, "Y25Bearing" + axle + side)
        checks["nominal_fit"][f"Carrier_{side}_axle_{axle}_cup_mm"] = clearance("Y25Carrier" + side, "Y25Bearing" + axle + side)
pin = Part.makeCylinder(1.50, 2.94, App.Vector(0, 0, 9.37))
pivot = item("Y25BolsterL")
if pivot.common(pin).Volume > 0.00001:
    raise AssertionError("3.00 mm yaw shoulder interference")
checks["nominal_fit"]["3_mm_shoulder_radial_mm"] = round(pivot.distToShape(pin)[0], 6)
if doc.getObject("StructuralUnderframe"):
    annulus = pivot.common(Part.makeCylinder(2.0, 5.0, App.Vector(0, 0, 8.0), App.Vector(0, 0, 1)))
    for end in ("A", "B"):
        shoulder = item("Shoulder" + end)
        axial_gap = annulus.BoundBox.ZMin - shoulder.BoundBox.ZMin
        if not math.isclose(axial_gap, .15, abs_tol=1e-6):
            raise AssertionError(f"Bogie axial-retention clearance {axial_gap} mm at body end {end}")
        checks["nominal_fit"][f"End_{end}_washer_retained_axial_freedom_mm"] = round(axial_gap, 6)
names = ["Y25BolsterL"]
names += [f"Y25{kind}{suffix}" for kind, suffixes in
          (("Carrier", ("L", "R")), ("WeldedSide", ("L", "R")),
           ("EndTie", ("A", "B")), ("Wheelset", ("A", "B")), ("Brake", ("A", "B")),
           ("Suspension", ("AL", "AR", "BL", "BR")), ("Bearing", ("AL", "AR", "BL", "BR")))
          for suffix in suffixes]
shapes = {name: item(name) for name in names}
worst_overlap = 0.
pairs = 0
for (first_name, first), (second_name, second) in itertools.combinations(shapes.items(), 2):
    pairs += 1
    if first.BoundBox.intersect(second.BoundBox):
        overlap = first.common(second).Volume
        if overlap > 0.00001:
            raise AssertionError((first_name, second_name, overlap))
        worst_overlap = max(worst_overlap, overlap)
checks["nominal_fit"]["single_solid_definitions"] = len(shapes)
checks["nominal_fit"]["checked_component_pairs"] = pairs
checks["nominal_fit"]["largest_nominal_intersection_mm3"] = round(worst_overlap, 8)
coupons = {}
for name, expected in (
    ("BogieBearingSeatMatrix", [2.00, 2.05, 2.10, 2.15, 3.00, 3.05, 3.10, 3.15]),
    ("BogiePivotBoreMatrix", [3.05, 3.10, 3.20, 3.30]),
):
    if doc.getObject(name):
        curves = (edge.Curve for edge in item(name).Edges)
        diameters = sorted({round(curve.Radius * 2, 3) for curve in curves
                            if isinstance(curve, Part.Circle) and curve.Radius >= 1.0})
        if diameters != expected:
            raise AssertionError(f"Unexpected coupon bore readings {name}: {diameters}")
        coupons[name] = diameters
checks["nominal_fit"]["coupon_bores_and_recesses_mm"] = coupons
# Check a rotational envelope with closed cylindrical treads and a 2.00 mm
# shaft rounding out the thinner visual shaft reference. The filled tyre
# envelope encloses every rotational angle of the reference wheels.
table = doc.Parameters
wheelbase = float(table.BogieWheelbase.Value)
radius = float(table.WheelTreadDiameter.Value) / 2
inner_face = float(table.WheelBackToBack.Value) / 2
point_span = float(table.AxlePointSpan.Value)
for axle, sign in (("A", -1), ("B", 1)):
    x = sign * wheelbase / 2
    envelope = [Part.makeCylinder(1., point_span - 3.5,
                                  App.Vector(x, -point_span / 2 + 1.75, radius),
                                  App.Vector(0, 1, 0))]
    for side in (-1, 1):
        face = App.Vector(0, side, 0)
        envelope.extend((
            Part.makeCylinder(radius + .58, .57, App.Vector(x, side * inner_face, radius), face),
            Part.makeCylinder(radius + .05, 1.92, App.Vector(x, side * (inner_face + .53), radius), face),
            Part.makeCylinder(1.64, 2.60, App.Vector(x, side * (inner_face - .05), radius), face),
        ))
    swept = Part.makeCompound(envelope)
    targets = [item("Y25Brake" + axle), item("Y25CarrierL"), item("Y25CarrierR")]
    for other in targets:
        if swept.common(other).Volume > .00001:
            raise AssertionError("Closed rotating envelope intersects fixed bogie furniture at axle " + axle)
    checks["nominal_fit"][f"Axle_{axle}_full_rotation_envelope_min_clearance_mm"] = round(
        min(swept.distToShape(other)[0] for other in targets), 6)
base = doc.Parameters.getCellFromAlias("BogieWheelbase")
bore = doc.Parameters.getCellFromAlias("BogiePivotBore")
doc.Parameters.set(base, "24.50 mm")
doc.Parameters.set(bore, "3.30 mm")
doc.recompute()
assert math.isclose(item("Y25WheelsetB").BoundBox.Center.x - item("Y25WheelsetA").BoundBox.Center.x, 24.5, abs_tol=1e-6)
assert math.isclose(item("Y25WeldedSideL").BoundBox.XLength, 24.5 + 16.42, abs_tol=1e-6)
assert math.isclose(item("Y25BearingBL").BoundBox.Center.x, 12.25, abs_tol=1e-6)
assert math.isclose(item("Y25BolsterL").distToShape(pin)[0], .15, abs_tol=1e-6)
checks["native_roundtrip"]["changed_wheelbase_mm"] = 24.50
checks["native_roundtrip"]["changed_pivot_bore_mm"] = 3.30
checks["native_roundtrip"]["status"] = "PASS"
App.closeDocument(doc.Name)
print(json.dumps(checks, indent=2))
