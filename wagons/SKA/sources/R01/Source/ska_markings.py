"""Display-only paint and identity marks for the weathered SKA conversion."""

from pathlib import Path

import FreeCAD as App
import Part


V = App.Vector
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


def face(x, z, width, height):
    vertices = [V(a, b, 0) for a, b in ((x, z), (x + width, z),
                (x + width, z + height), (x, z + height), (x, z))]
    return Part.Face(Part.makePolygon(vertices))


def text_face(text, x, z, height):
    wires = Part.makeWireString(text, str(FONT.parent) + "/", FONT.name, height)
    shapes = Part.Compound([Part.makeFace(glyph, "Part::FaceMakerBullseye") for glyph in wires])
    bb = shapes.BoundBox
    shapes.translate(V(x - bb.XMin, z - bb.YMin, 0))
    return shapes


def marking(model, name, label, shapes, side, y, colour):
    profile = Part.Compound(shapes)
    profile.rotate(V(), V(1, 0, 0), 90)
    if side > 0:
        profile.rotate(V(), V(0, 0, 1), 180)
    feature = model.feature("Part::Feature", "SKAMarking" + name)
    feature.Shape = profile
    feature.setExpression("Placement.Base.y", f"{side} * ({y})")
    feature.setExpression("Placement.Base.z", "Dims.FloorTop * 1 mm")
    model.component(feature, label, "markings", "Display", colour, explode=(0, 0, 8), step=False)


def add_markings(model):
    if not FONT.is_file():
        raise FileNotFoundError(f"SKA markings require DejaVu Sans Bold: {FONT}")
    fascia = "(Dims.BodyWidth - 1.10) * 0.5 mm"
    for side, tag, x in ((-1, "Near", 9.00), (1, "Far", -17.0)):
        paint = [face(a, -1.23, width, 0.70) for a, width in
                 ((-60, 28.1), (-22.4, 25.2), (4.1, 3.0), (20.9, 8.4), (45, 13.5))]
        marking(model, "Red" + tag, "Weathered red fascia paint", paint, side,
                f"{fascia} + 0.014 mm", (0.335, 0.174, 0.151))
        patches = [face(x, -1.37, 9.30, 1.23), face(x + 20.1, -1.23, 4.8, 0.78)]
        marking(model, "Board" + tag, "Reconstructed TOPS panel and small dark patch", patches, side,
                f"{fascia} + 0.023 mm", (0.113, 0.109, 0.105))
        lettering = [text_face("SKA", x + 0.35, -1.12, 0.60), text_face("460659", x + 3.0, -1.12, 0.60)]
        marking(model, "Code" + tag, "Reconstructed SKA 460659 identity", lettering, side,
                f"{fascia} + 0.035 mm", (0.67, 0.66, 0.61))
    paint = [face(a, z, w, h) for a, z, w, h in ((-54.5,-2.75,.7,.34), (-47.3,-2.88,1.18,.37),
             (-27.2,-3.05,1.30,.38), (-16.6,-3.24,.55,1.01), (-5.9,-3.31,1.92,.44),
             (8.1,-3.32,.78,.35), (21.7,-3.18,1.31,.33), (40.2,-3.32,1.38,.41),
             (55.5,-3.18,.81,.31))]
    marking(model, "WhiteNear", "Visible pale operating-paint traces | approximate", paint, -1,
            "15.765 mm", (0.62, 0.62, 0.56))
