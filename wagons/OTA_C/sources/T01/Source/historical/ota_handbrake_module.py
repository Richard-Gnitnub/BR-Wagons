"""One observed-side static handbrake detail for OTA-C 112380.

The native sketches follow the visible 1987 photograph silhouette.  They are
not engineering drawings: the photo registration, deliberately unresolved
details and print adaptations are recorded in the returned metadata.  No
opposite-side fitting or concealed brake linkage is generated.
"""

PHOTO_URL = 'https://www.flickr.com/photos/36034969@N08/6916231300'
PHOTO_IMAGE_URL = 'https://live.staticflickr.com/5315/6916231300_d37538a509_o.jpg'


def register_handbrake_parameters(ctx):
    """Add native spreadsheet dimensions, without rebuilding any geometry."""
    parameter, known = ctx['parameter'], ctx['rows']
    definitions = [
        ('PrototypeOTAHandbrakeGuideX', '400 mm',
         'PHOTO ESTIMATE: nine-stake perspective registration; near photographed end assigned -X', False),
        ('PrototypeOTAHandbrakeXUncertainty', '200 mm',
         'Estimated position uncertainty; photo perspective/occlusion, not an engineering tolerance', False),
        ('OTAHandbrakeGuideX', '=PrototypeOTAHandbrakeGuideX / Scale',
         'Observed-side guide centre; positive X from wagon centre', True),
        ('OTAHandbrakeBackY', '=-16.7 mm',
         'Model rear face, 0.1 mm outside inherited flange envelope', False),
        ('OTAHandbrakeDepth', '0.4 mm',
         'Trial plate depth, not measured steel gauge', False),
        ('OTAHandbrakeGuideWidth', '0.9 mm',
         'Regularised photographic guide width; model estimate', False),
        ('OTAHandbrakeGuideWall', '0.26 mm',
         'Trial minimum open-guide wall; print adaptation', False),
        ('OTAHandbrakeGuideTop', '=FloorTop - 1.05 mm',
         'Estimated guide top from the 1987 photograph', True),
        ('OTAHandbrakeGuideBottom', '=FloorTop - 10.05 mm',
         'Estimated guide lower end, above rail level', True),
        ('OTAHandbrakeLeverDepth', '0.25 mm',
         'Thin visible bent lever; overlaps guide to make one printable solid', False),
        ('OTAHandbrakeLinkDepth', '0.35 mm',
         'Open hanging link depth, photo-led model adaptation', False),
        ('OTAHandbrakePivotRadius', '0.50 mm',
         'Visible round pivot boss; radius inferred from silhouette', False),
        ('OTAHandbrakeGlueTabWidth', '0.9 mm',
         'Hidden assembly tab width at the guide head', False),
    ]
    for alias, value, note, formula in definitions:
        if alias not in known:
            parameter(alias, value, note, formula)


def build_handbrake_detail(ctx):
    """Return one native connected part and its bounded photographic evidence."""
    register_handbrake_parameters(ctx)
    App, doc, P = ctx['App'], ctx['doc'], ctx['P']
    profile_pad, traced_pad = ctx['profile_pad'], ctx['traced_pad']
    cylinder, fuse, cut = ctx['cylinder'], ctx['fuse'], ctx['cut']
    doc.recompute()
    side_rotation = App.Rotation(App.Vector(1, 0, 0), 90)

    centre = P('OTAHandbrakeGuideX')
    floor = P('FloorTop')
    back_y = P('OTAHandbrakeBackY')
    top, bottom = P('OTAHandbrakeGuideTop'), P('OTAHandbrakeGuideBottom')
    half = P('OTAHandbrakeGuideWidth') + ' / 2'
    wall = P('OTAHandbrakeGuideWall')

    def mm(number):
        return '%.9g mm' % number

    def pos(x, z):
        """Profile poles: local X about guide, Z offset below timber floor."""
        return ('100 mm + (' + centre + ') + ' + mm(x),
                '(' + floor + ') + ' + mm(z))

    def location(y):
        return ['-100 mm', y, '0 mm']

    def traced(name, raw, y, depth):
        return traced_pad(name, [[pos(x, z) for x, z in segment]
                                for segment in raw],
                          location(y), side_rotation, depth)

    def union(name, objects):
        result = fuse(name, objects)
        result.Refine = False
        return result

    def subtract(name, base, tools):
        result = cut(name, base, tools)
        result.Refine = False
        if hasattr(result.Tool, 'Refine'):
            result.Tool.Refine = False
        return result

    # A narrow guide with eased top/bottom ends. The unresolved tiny guide
    # perforations are represented by one long opening, not invented hole rows.
    left = '100 mm + (' + centre + ') - (' + half + ')'
    right = '100 mm + (' + centre + ') + (' + half + ')'
    cx = '100 mm + (' + centre + ')'
    outer = [
        [(left, bottom + ' + 0.30 mm'), (left, top + ' - 0.30 mm')],
        [(left, top + ' - 0.30 mm'), (left, top), (cx, top)],
        [(cx, top), (right, top), (right, top + ' - 0.30 mm')],
        [(right, top + ' - 0.30 mm'), (right, bottom + ' + 0.30 mm')],
        [(right, bottom + ' + 0.30 mm'), (right, bottom), (cx, bottom)],
        [(cx, bottom), (left, bottom), (left, bottom + ' + 0.30 mm')],
    ]
    guide_blank = traced_pad('OTAHandbrakeGuideBlank', outer,
        location(back_y), side_rotation, P('OTAHandbrakeDepth'))
    inner_left, inner_right = left + ' + ' + wall, right + ' - ' + wall
    slot = profile_pad('OTAHandbrakeGuideOpening',
        [(inner_left, bottom + ' + 0.40 mm'),
         (inner_right, bottom + ' + 0.40 mm'),
         (inner_right, top + ' - 1.40 mm'),
         (inner_left, top + ' - 1.40 mm')],
        location(back_y + ' + 0.05 mm'), side_rotation,
        P('OTAHandbrakeDepth') + ' + 0.10 mm')
    guide = subtract('OTAHandbrakeOpenGuide', guide_blank, [slot])

    # Observed bent lever outline, regularised from the small scanned image.
    # Its white-ended hooked grip is geometry; paint is left to presentation.
    lever_outline = [
        [(-7.60, -4.00), (-7.35, -3.35)],
        [(-7.35, -3.35), (-6.00, -2.65), (-4.30, -2.35)],
        [(-4.30, -2.35), (-3.40, -1.95), (-2.10, -2.15)],
        [(-2.10, -2.15), (0.40, -2.65)],
        [(0.40, -2.65), (1.20, -2.65)],
        [(1.20, -2.65), (1.35, -1.80)],
        [(1.35, -1.80), (1.65, -1.50), (1.82, -1.75)],
        [(1.82, -1.75), (1.70, -3.00)],
        [(1.70, -3.00), (1.20, -3.25), (0.25, -3.20)],
        [(0.25, -3.20), (-2.20, -2.70)],
        [(-2.20, -2.70), (-3.20, -2.55), (-4.30, -3.00)],
        [(-4.30, -3.00), (-6.85, -4.25)],
        [(-6.85, -4.25), (-7.60, -4.00)],
    ]
    lever = traced('OTAHandbrakeLever', lever_outline,
        back_y + ' - 0.20 mm', P('OTAHandbrakeLeverDepth'))

    # The separate visible round boss overlaps the lever; its concealed shaft
    # and all underframe linkage remain outside this detail's scope.
    pivot = cylinder('OTAHandbrakeVisiblePivot', P('OTAHandbrakePivotRadius'),
        '0.32 mm', centre + ' - 7.10 mm', back_y + ' - 0.14 mm',
        floor + ' - 3.75 mm', '-y')

    link_outer = [
        [(-4.55, -3.15), (-4.20, -2.80), (-3.70, -3.10)],
        [(-3.70, -3.10), (-2.70, -6.85)],
        [(-2.70, -6.85), (-2.48, -7.38), (-2.96, -7.64)],
        [(-2.96, -7.64), (-3.40, -7.91), (-3.86, -7.50)],
        [(-3.86, -7.50), (-4.88, -3.85)],
        [(-4.88, -3.85), (-5.00, -3.45), (-4.55, -3.15)],
    ]
    link_inner = [
        [(-4.27, -3.50), (-4.08, -3.26), (-3.95, -3.50)],
        [(-3.95, -3.50), (-2.99, -6.99)],
        [(-2.99, -6.99), (-2.88, -7.24), (-3.12, -7.39)],
        [(-3.12, -7.39), (-3.36, -7.52), (-3.58, -7.27)],
        [(-3.58, -7.27), (-4.59, -3.81)],
        [(-4.59, -3.81), (-4.66, -3.65), (-4.27, -3.50)],
    ]
    link_blank = traced('OTAHandbrakeHangingLinkBlank', link_outer,
        back_y, P('OTAHandbrakeLinkDepth'))
    link_cutout = traced('OTAHandbrakeHangingLinkOpening', link_inner,
        back_y + ' + 0.05 mm', P('OTAHandbrakeLinkDepth') + ' + 0.10 mm')
    link = subtract('OTAHandbrakeOpenHangingLink', link_blank, [link_cutout])

    # Deliberate zero-volume glue contact with the inherited top-flange outer
    # face. The tab has no material inside |Y|16.6. The model tab is not claimed
    # as an observed prototype mounting or hidden linkage.
    tab_half = P('OTAHandbrakeGlueTabWidth') + ' / 2'
    glue_tab = profile_pad('OTAHandbrakeGlueContactTab',
        [('100 mm + (' + centre + ') - (' + tab_half + ')',
          P('DeckUnderside') + ' - ' + P('T04FrameLipThickness')),
         ('100 mm + (' + centre + ') + (' + tab_half + ')',
          P('DeckUnderside') + ' - ' + P('T04FrameLipThickness')),
         ('100 mm + (' + centre + ') + (' + tab_half + ')', P('DeckUnderside')),
         ('100 mm + (' + centre + ') - (' + tab_half + ')', P('DeckUnderside'))],
        location('-' + P('T04FrameFlangeOuterY')),
        side_rotation,
        '-(' + back_y + ') - ' + P('T04FrameFlangeOuterY') + ' + 0.05 mm')

    result = union('OTAHandbrakeObservedLeft', [guide, lever, pivot, link, glue_tab])
    result.Label = 'OTA handbrake — observed side, static photo estimate'
    result.addProperty('App::PropertyString', 'ModellingNote', 'Provenance')
    result.ModellingNote = (
        'One negative-Y cosmetic assembly, from Adrian Nicholls 112380 at Taynuilt '
        '30 August 1987. Guide X estimated +400 +/-200 prototype mm by nine-stake '
        'perspective registration. Depth, mounts and regularised profiles are '
        'model adaptations. One long guide slot replaces unresolved perforations. '
        'No opposite-side fitting or hidden linkage is claimed.')
    result.addProperty('App::PropertyString', 'SourceURL', 'Provenance')
    result.SourceURL = PHOTO_URL
    doc.recompute()
    if result.Shape.isNull() or not result.Shape.isValid() or len(result.Shape.Solids) != 1:
        raise RuntimeError('OTA static handbrake did not form one valid connected solid.')
    bb = result.Shape.BoundBox
    half_width_q = ctx['sheet'].evalExpression(P('OTAOverallWidth') + ' / 2')
    half_width = float(half_width_q.Value if hasattr(half_width_q, 'Value') else half_width_q)
    if bb.YMin < -half_width - 1e-7:
        raise RuntimeError('OTA static handbrake exceeds the diagram overall width.')
    return {
        'parts': [result],
        'metadata': {
            'scope': 'One static observed-side lever, guide, pivot and open hanging link; no hidden linkage.',
            'side': 'negative Y / Left display side',
            'source_page': PHOTO_URL,
            'source_image': PHOTO_IMAGE_URL,
            'source_vehicle': 'OTA-C 112380, Taynuilt, 30 August 1987, Adrian Nicholls',
            'guide_x_estimate_prototype_mm': 400,
            'guide_x_uncertainty_prototype_mm': 200,
            'orientation_convention': 'Photographed near end assigned negative X; physical A/B end identity unknown.',
            'registration': {
                'stake_x_prototype_mm': [-4550, -3550, -1850, -850, 0, 850, 1850, 3550, 4550],
                'stake_centre_u_pixels': [571.5, 656.5, 759.5, 817.5, 853.0, 891.0, 926.5, 982.5, 1012.0],
                'photo_dimensions_pixels': [1150, 796],
                'method': 'Least-squares 1D projective fit u=(a*X+b)/(c*X+1); approximate same-plane centreline picks.',
                'a': 0.09749517024494793,
                'b': 854.4809704333171,
                'c': 0.00006236307217477588,
                'rms_residual_pixels': 2.0175304630653086,
                'guide_u_pixels_approx': 872,
                'fitted_guide_x_prototype_mm_approx': 406.34,
            },
            'uncertain': ['plate gauges', 'exact guide perforations', 'concealed pivot and attachments',
                          'end identity', 'opposite-side installation'],
            'model_adaptations': ['0.4 mm guide depth', '0.26 mm guide walls',
                                  'one continuous guide opening', 'small top-flange glue-contact tab',
                                  'fused static link and lever'],
            'glue_contact': 'Tab rear face at Y=-T04FrameFlangeOuterY; DeckUnderside-lip to DeckUnderside; zero-volume contact.',
        },
    }
