"""Display-only solebar markings for SDA 460920 in February 1989."""

from pathlib import Path

import FreeCAD as App
import Part


V = App.Vector
PAINT = (0.64, 0.59, 0.47)
FADED_PAINT = (0.49, 0.45, 0.37)
BOARD = (0.105, 0.093, 0.079)
LETTERING = (0.68, 0.64, 0.53)
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

# Approximate location and size of visible paint remnants along the photographed
# deck edge. No fragment claims to transcribe the worn character underneath it.
NEAR_FRAGMENTS = [(-57.2, 1.1), (-53.3, 1.8), (-47.1, 1.6), (-35.5, 2.6), (-23.8, 1.3),
                  (-19.2, 1.0), (-3.5, 2.1), (12.8, 1.25), (22.6, 2.1), (38.4, 2.3),
                  (47.1, 0.9), (53.4, 1.17), (60.9, 1.37)]
FAR_FRAGMENTS = [(-49.5, 1.25), (-28.6, 1.0), (8.6, 1.4), (31.8, 1.3), (52.5, 1.0)]


def planar_face(points):
    vertices = [V(x, y, 0) for x, y in points]
    return Part.Face(Part.makePolygon([*vertices, vertices[0]]))


def fragment(x, width, index):
    z = -0.98 + 0.12 * (index % 3)
    height = 0.37 + 0.07 * (index % 4)
    return planar_face([(x, z + 0.07), (x + width * 0.69, z), (x + width, z + height * 0.37),
                        (x + width * 0.84, z + height), (x + width * 0.13, z + height * 0.88)])


def text_face(text, x, z, height):
    wires = Part.makeWireString(text, str(FONT.parent) + "/", FONT.name, height)
    glyphs = [Part.makeFace(glyph, "Part::FaceMakerBullseye") for glyph in wires]
    shapes = Part.Compound(glyphs)
    bounds = shapes.BoundBox
    shapes.translate(V(x - bounds.XMin, z - bounds.YMin, 0))
    return shapes


def marking(model, name, label, shapes, side, y_expression, colour):
    # The source shapes lie on local XZ with their show face facing the lens.
    profile = Part.Compound(shapes)
    profile.rotate(V(), V(1, 0, 0), 90)
    if side > 0:
        profile.rotate(V(), V(0, 0, 1), 180)
    feature = model.feature("Part::Feature", "SDAMarking" + name)
    feature.Shape = profile
    feature.setExpression("Placement.Base.y", y_expression)
    feature.setExpression("Placement.Base.z", "Dims.FloorTop * 1 mm")
    model.component(feature, label, "markings", "Display", colour, explode=(0, 0, 8), step=False)


def add_markings(model):
    """Apply visible weathered fragments and a legible reconstructed identity board."""
    if not FONT.is_file():
        raise FileNotFoundError(f"SDA markings require DejaVu Sans Bold: {FONT}")
    for side, tag, fragments, paint in ((-1, "Near", NEAR_FRAGMENTS, PAINT), (1, "Far", FAR_FRAGMENTS, FADED_PAINT)):
        sign = "-" if side < 0 else ""
        edge = f"{side} * ((Dims.BodyWidth - 1.10) * 0.5 mm + 0.012 mm)"
        marking(model, "Paint" + tag, f"Weathered deck-edge paint remnants | {tag.lower()} side",
                [fragment(x, width, i) for i, (x, width) in enumerate(fragments)], side, edge, paint)

        left = -50.0
        board = planar_face([(left, -3.98), (left + 8.2, -3.98), (left + 8.2, -2.28), (left, -2.28)])
        marking(model, "Board" + tag, f"Reconstructed TOPS board | {tag.lower()} side", [board],
                side, f"{sign}15.770 mm", BOARD)
        letters = [text_face("SDA", left + 0.42, -3.48, 0.73), text_face("460920", left + 2.53, -3.48, 0.73)]
        marking(model, "Text" + tag, f"SDA 460920 | reconstructed lettering | {tag.lower()} side",
                letters, side, f"{sign}15.791 mm", LETTERING)
