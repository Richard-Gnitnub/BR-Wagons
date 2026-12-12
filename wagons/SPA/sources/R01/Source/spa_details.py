"""OO detail geometry for SPA 460770 in its November 1988 condition.

The dated Llanwern broadside and BR SP020A Issue 3 establish visible
patterns. The close-up shapes and tiny attachment sizes are interpreted.
The hidden side's markings follow the observed side's reading order.
"""

from pathlib import Path

import FreeCAD as App
import Part

V = App.Vector
HINGE_STATIONS = ((0.24, 0.55, 0.81), (0.27, 0.78), (0.17, 0.43, 0.75))
WHITE = (0.94, 0.94, 0.87)
BLACK = (0.07, 0.07, 0.07)


def _side_box(side, x, y_inner, z, dx, dy, dz):
    y = y_inner if side > 0 else -y_inner - dy
    return Part.makeBox(dx, dy, dz, V(x, y, z))


def _end_box(end, x_inner, y, z, dx, dy, dz):
    x = x_inner if end > 0 else -x_inner - dx
    return Part.makeBox(dx, dy, dz, V(x, y, z))


def _joined(base, fittings):
    return base.multiFuse(fittings).removeSplitter()


def _door_bays(half_length, stanchion_xs):
    edges = (-half_length, *sorted(stanchion_xs), half_length)
    return tuple(zip(edges[:-1], edges[1:]))


def _hinge(side, x, face, deck):
    y_axis = face + 0.37
    z_axis = deck + 0.13
    heel = _side_box(side, x - 0.62, face - 0.28, deck + 0.16,
                     1.24, 0.81, 1.28)
    barrel = Part.makeCylinder(0.46, 2.18, V(x - 1.09, side * y_axis, z_axis),
                               V(1, 0, 0))
    cap = Part.makeCylinder(0.30, 2.44, V(x - 1.22, side * y_axis, z_axis),
                            V(1, 0, 0))
    return _joined(heel, [barrel, cap])


def _catch(side, x, face, deck, top, inward):
    width = 1.03
    x_left = x if inward > 0 else x - width
    x_pin = x_left + width / 2
    mount = _side_box(side, x_left, face - 0.27, deck + 0.66,
                      width, 0.71, top - deck - 1.08)
    lower = _side_box(side, x_left - 0.1, face - 0.10, deck + 0.51,
                      width + 0.2, 0.76, 0.57)
    keeper = _side_box(side, x_left - 0.1, face - 0.11, top - 1.42,
                       width + 0.2, 0.95, 0.80)
    pin = Part.makeCylinder(0.22, 1.28,
                            V(x_pin, side * (face + 0.52), top - 1.55), V(0, 0, 1))
    head = Part.makeCylinder(0.31, 0.24,
                             V(x_pin, side * (face + 0.52), top - 0.46), V(0, 0, 1))
    return _joined(mount, [lower, keeper, pin, head])


def _spring(side, x, face, deck, solebar_face):
    # Inferred cartridge geometry under the black body sill.
    z_axis = deck - 0.95
    y_axis = face - 0.52
    mounting = _side_box(side, x - 2.20, solebar_face - 0.24, deck - 1.84,
                         4.40, face - solebar_face + 0.41, 0.75)
    body = Part.makeCylinder(0.50, 3.25, V(x - 1.625, side * y_axis, z_axis),
                             V(1, 0, 0))
    rings = [Part.makeCylinder(0.59, 0.41, V(x + offset, side * y_axis, z_axis),
                               V(1, 0, 0)) for offset in (-1.48, 1.07)]
    rod = Part.makeCylinder(0.24, 4.20, V(x - 2.10, side * y_axis, z_axis),
                            V(1, 0, 0))
    link = _side_box(side, x - 0.35, face - 0.72, deck - 1.15,
                     0.70, 0.83, 1.24)
    return _joined(mounting, [body, *rings, rod, link])


def _lash_eye(side, x, face, deck):
    y = face - 1.02
    mount = _side_box(side, x - 0.42, y - 0.43, deck - 0.94,
                       0.84, 0.83, 1.19)
    eye = Part.makeTorus(0.48, 0.22, V(x, side * y, deck - 1.10), V(0, 1, 0))
    return _joined(mount, [eye])


def _end_stiffeners(end, length, width, deck, top):
    shapes = []
    for side in (-1, 1):
        y = side * width * 0.39
        foot = _end_box(end, length - 0.24, y - 0.76, deck - 1.72,
                        0.49, 1.52, top - deck + 1.63)
        web = _end_box(end, length + 0.08, y - 0.29, deck - 1.65,
                       0.79, 0.58, top - deck + 1.48)
        flange = _end_box(end, length + 0.68, y - 0.55, deck - 1.58,
                          0.33, 1.10, top - deck + 1.37)
        shapes.append(_joined(foot, [web, flange]))
    return Part.Compound(shapes)


def door_details(body_half_len, body_half_wid, deck_z, door_top_z,
                 stanchion_xs, wagon_number="460770", *, solebar_outer_y=None):
    """Return BRep solid compounds in model mm, X longitudinal.

    doorL1–3 face -Y, doorR1–3 face +Y, both in increasing X. Their
    0.27 mm feet enter the door skin. Spring groups attach below the doors
    and can use a separate solebar datum. Lash groups attach to the deck
    underside. End details fit the face at +/- body_half_len.
    """
    if len(stanchion_xs) != 2:
        raise ValueError("Production SPA needs two intermediate stanchions")
    if not str(wagon_number).isdigit():
        raise ValueError("Wagon number must consist of digits")
    solebar_face = body_half_wid - 1.25 if solebar_outer_y is None else solebar_outer_y
    bays = _door_bays(body_half_len, stanchion_xs)
    out = {}
    for side, name in ((-1, "L"), (1, "R")):
        stations = HINGE_STATIONS if side < 0 else tuple(
            tuple(1.0 - position for position in reversed(group))
            for group in reversed(HINGE_STATIONS)
        )
        springs, lashings = [], []
        for bay, ((left, right), offsets) in enumerate(zip(bays, stations), 1):
            span = right - left
            hinge_xs = [left + span * position for position in offsets]
            features = [_hinge(side, x, body_half_wid, deck_z) for x in hinge_xs]
            features.extend((
                _catch(side, left + 2.06, body_half_wid, deck_z, door_top_z, 1),
                _catch(side, right - 2.06, body_half_wid, deck_z, door_top_z, -1),
            ))
            out[f"door{name}{bay}"] = Part.Compound(features)
            springs.extend(_spring(side, x, body_half_wid, deck_z, solebar_face)
                           for x in hinge_xs)
            lashings.append(_lash_eye(side, left + span * 0.38,
                                     body_half_wid, deck_z))
        out[f"spring{name}"] = Part.Compound(springs)
        out[f"lash{name}"] = Part.Compound(lashings)
        out[f"end{name}"] = _end_stiffeners(side, body_half_len, body_half_wid,
                                           deck_z, door_top_z)
    return out


_FONT_OPTIONS = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
)


def _face(points):
    vectors = [V(x, z, 0) for x, z in points]
    return Part.Face(Part.makePolygon(vectors + [vectors[0]]))


def _rect(x, z, width, height):
    return _face(((x, z), (x + width, z), (x + width, z + height), (x, z + height)))


def _frame(x, z, width, height, line):
    return _rect(x, z, width, height).cut(
        _rect(x + line, z + line, width - 2 * line, height - 2 * line)
    )


def _label(word, x, z, height, max_width, font):
    wires = Part.makeWireString(word, str(font.parent) + "/", font.name, height)
    glyphs = [Part.makeFace(glyph, "Part::FaceMakerBullseye") for glyph in wires]
    text = Part.Compound(glyphs)
    bounds = text.BoundBox
    scale = min(1.0, max_width / bounds.XLength)
    if scale < 1.0:
        text.scale(scale)
        bounds = text.BoundBox
    text.translate(V(x - bounds.XMin, z - bounds.YMin, 0))
    return text


def _double_arrow(x, z, width, height):
    arrow = (
        (0.00, 0.15), (0.37, 0.15), (0.79, 0.00), (1.00, 0.00),
        (0.58, 0.15), (1.00, 0.15), (1.00, 0.34), (0.50, 0.34),
        (0.88, 0.62), (1.00, 0.62), (1.00, 0.81), (0.64, 0.81),
        (0.21, 1.00), (0.00, 1.00), (0.42, 0.81), (0.00, 0.81),
        (0.00, 0.62), (0.58, 0.62), (0.20, 0.34), (0.00, 0.34),
    )
    return _face(tuple((x + u * width, z + v * height) for u, v in arrow))


def _place_markings(shapes, side, face):
    compound = Part.Compound(shapes)
    compound.rotate(V(), V(1, 0, 0), 90.0)
    if side > 0:
        compound.rotate(V(), V(0, 0, 1), 180.0)
    compound.translate(V(0, side * face, 0))
    return compound


def door_markings(body_half_len, body_half_wid, deck_z, door_top_z,
                  stanchion_xs, wagon_number="460770", *, font_path=None):
    """Return named (shape, colour) layers for display or decal artwork.

    These thin glyph faces belong only to the display geometry. The small
    unreadable photo legends are rendered as graphic fragments.
    """
    font = (next((item for item in _FONT_OPTIONS if item.is_file()), None)
            if font_path is None else Path(font_path))
    if font is None or not font.is_file():
        raise FileNotFoundError("Set font_path to a condensed sans-serif TrueType file")
    out = {}
    height = door_top_z - deck_z
    for side, name in ((-1, "L"), (1, "R")):
        screen_edges = tuple(-side * x for x in stanchion_xs)
        first, _, last = _door_bays(body_half_len, screen_edges)
        left, right = first
        span = right - left
        z = deck_z + height * 0.17
        tops_x = left + span * 0.13
        tops_w = span * 0.17
        tops_h = height * 0.68
        white = [
            _frame(tops_x, z, tops_w, tops_h, 0.085),
            _label("SPA", tops_x + tops_w * 0.16, z + tops_h * 0.68,
                   height * 0.21, tops_w * 0.65, font),
            _label(str(wagon_number), tops_x + tops_w * 0.07, z + tops_h * 0.09,
                   height * 0.19, tops_w * 0.88, font),
            _rect(tops_x + tops_w * 0.12, z + tops_h * 0.51, tops_w * 0.76, 0.10),
            _rect(tops_x + tops_w * 0.16, z + tops_h * 0.42, tops_w * 0.57, 0.10),
            _double_arrow(left + span * 0.35, z + height * 0.095,
                          span * 0.12, height * 0.36),
        ]
        word_x = left + span * 0.57
        word_w = span * 0.24
        word_z = deck_z + height * 0.285
        word_h = height * 0.31
        white.extend((
            _frame(word_x, word_z, word_w, word_h, 0.10),
            _label("Railfreight", word_x + word_w * 0.05, word_z + word_h * 0.16,
                   height * 0.24, word_w * 0.90, font),
        ))
        last_left, last_right = last
        last_span = last_right - last_left
        chart_x = last_left + last_span * 0.60
        chart_z = deck_z + height * 0.18
        for column in range(5):
            tick_x = chart_x + column * last_span * 0.022
            white.append(_rect(tick_x, chart_z + height * 0.16, 0.15, 0.17))
            for row in range(3):
                white.append(_rect(tick_x + 0.037, chart_z + row * height * 0.044,
                                   0.07, 0.15))
        badge_x = last_left + last_span * 0.77
        badge_w = last_span * 0.105
        badge_h = height * 0.21
        white.extend((
            _frame(badge_x, chart_z - 0.08, badge_w, badge_h, 0.11),
            _rect(badge_x + badge_w * 0.08, chart_z + badge_h * 0.64, badge_w * 0.70,
                  0.12),
        ))
        out[f"markings{name}"] = (_place_markings(white, side, body_half_wid + 0.016),
                                  WHITE)
        badge = _rect(badge_x, chart_z - 0.08, badge_w, badge_h)
        out[f"badge{name}"] = (_place_markings([badge], side, body_half_wid + 0.010),
                               BLACK)
    return out
