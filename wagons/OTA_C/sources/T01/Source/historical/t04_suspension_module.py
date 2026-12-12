"""Native T04 bearing anchors and source-led three-dimensional axleboxes.

The hidden anchor accommodates bought bearings and an M1.6 fixing. It is not
claimed as a reconstruction of the prototype's internal bearing arrangement.
"""

from t04_spring_detail_module import build_spring


def build_suspension(env):
    App, doc, P = (env[k] for k in ('App', 'doc', 'P'))
    profile_pad, box, cylinder, cone, fuse, cut, hexnut = (
        env[k] for k in ('profile_pad', 'box', 'cylinder', 'cone', 'fuse', 'cut', 'hexnut'))
    result = []
    for axle in (-1, 1):
        xx = str(axle) + ' * ' + P('Wheelbase') + '/2'
        for side in (-1, 1):
            tag = ('Fixed' if axle < 0 else 'Rocker') + ('Left' if side < 0 else 'Right')
            sign = str(side)
            mouth = sign + ' * ' + P('BearingMouthSpacing') + '/2'
            outer = P('BearingMouthSpacing') + '/2 + ' + P('HolderWidth')
            hy = sign + ' * ' + P('HolderFixY')
            axis = 'y' if side > 0 else '-y'
            radius = P('AxleHeight') + ' - ' + P('HolderBottom')
            pieces = []

            # Circular rear housing and a genuine axial taper, not a flat cover.
            pieces.append(cylinder(tag+'BearingCasting', radius,
                                   P('HolderWidth')+' - 0.7 mm', xx, mouth,
                                   P('AxleHeight'), axis))
            taper = cone(tag+'CastingShoulder', radius, '1.55 mm', '0.7 mm', xx,
                         sign+' * ('+outer+' - 0.7 mm)', P('AxleHeight'))
            taper.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), App.Vector(0, side, 0))
            pieces.append(taper)
            pieces.append(cylinder(tag+'CastingRim', '1.55 mm', P('AxleboxLipDepth'),
                                   xx, sign+' * ('+outer+')', P('AxleHeight'), axis))
            pieces.append(cylinder(tag+'CastingLid', P('AxleboxCapDiameter')+'/2', P('AxleboxLidDepth'),
                                   xx, sign+' * ('+outer+' + '+P('AxleboxLipDepth')+')',
                                   P('AxleHeight'), axis))

            # The upper anchor reaches inboard above the wheels so the visible
            # casting need not move outwards to make room for the captive nut.
            inner_top = P('HolderFixY')+' - '+P('HolderAnchorWidth')+'/2'
            anchor_yz = [
                (inner_top, P('HolderAnchorBottom')),
                (inner_top, P('CarrierBottom')),
                (outer+' - 0.4 mm', P('CarrierBottom')),
                (outer, P('HolderNutBottom')+' + '+P('HolderNutDepth')),
                (outer, P('AxleHeight')+' + 1.8 mm'),
                (P('BearingMouthSpacing')+'/2', P('AxleHeight')+' + 1.8 mm'),
            ]
            pts = [('100 mm + '+sign+' * ('+y+')', z) for y, z in anchor_yz]
            anchor = profile_pad(tag+'UpperAnchor', pts,
                                 ['('+xx+') - '+P('HolderLength')+'/2', '-100 mm', '0 mm'],
                                 App.Rotation(App.Vector(0, 1, 0), App.Vector(0, 0, 1),
                                              App.Vector(1, 0, 0), 'ZXY'), P('HolderLength'))
            pieces.append(anchor)

            # Source-like guide shoulders and the neck above the circular case.
            plane_rot = App.Rotation(App.Vector(1, 0, 0), 90)
            def side_plate(suffix, coords, inboard, depth):
                q = [('100 mm + '+str(side*x)+' mm', P('AxleHeight')+' + '+str(z)+' mm')
                     for x, z in coords]
                y = sign+' * ('+inboard+' + '+depth+')' if side > 0 else '-('+inboard+')'
                return profile_pad(tag+suffix, q, ['('+xx+') - 100 mm', y, '0 mm'],
                                   plane_rot, depth)
            for end in (-1, 1):
                profile = [(end*1.6, -0.9), (end*2.4, -0.9),
                           (end*2.4, 0.9), (end*1.6, 0.9)]
                pieces.append(side_plate('GuideShoulder'+('L' if end < 0 else 'R'), profile,
                                         P('BearingMouthSpacing')+'/2', '2.15 mm'))
            pieces.append(side_plate('CastNeck', [(-1, 1.4), (1, 1.4), (1, 2.7), (-1, 2.7)],
                                     '13.0 mm', '('+outer+') - 13.0 mm'))

            # Key at the carrier interface: same removable, adjustable principle
            # as T03, now centred over the narrower inboard anchor.
            ky1 = '100 mm + ('+hy+') - '+P('HolderKeyWidth')+'/2'
            ky2 = '100 mm + ('+hy+') + '+P('HolderKeyWidth')+'/2'
            kz = P('CarrierBottom')
            kzt = kz+' + '+P('HolderKeyHeight')
            kp = ([(ky1,kz),(ky2,kz),(ky2+' - '+P('HolderKeyHeight'),kzt),(ky1,kzt)]
                  if side > 0 else
                  [(ky1,kz),(ky2,kz),(ky2,kzt),(ky1+' + '+P('HolderKeyHeight'),kzt)])
            pieces.append(profile_pad(tag+'HolderKey', kp,
                                      ['('+xx+') - '+P('HolderKeyLength')+'/2','-100 mm','0 mm'],
                                      App.Rotation(App.Vector(0,1,0), App.Vector(0,0,1),
                                                   App.Vector(1,0,0), 'ZXY'), P('HolderKeyLength')))
            pieces.extend(build_spring(env, tag, xx, side))
            raw = fuse(tag+'IntegratedCastingBlank', pieces)

            holes = [cylinder(tag+'BearingBody', P('BearingPocketDiameter')+'/2',
                              P('BearingPocketDepth'), xx, mouth, P('AxleHeight'), axis),
                     cylinder(tag+'BearingFlange', P('BearingFlangePocketDiameter')+'/2',
                              P('BearingFlangePocketDepth'), xx, mouth, P('AxleHeight'), axis),
                     cylinder(tag+'Bolt', P('HolderScrewClearance')+'/2', '5 mm', xx, hy,
                              P('HolderNutBottom')+' - 0.3 mm')]
            nut = hexnut(tag+'Nut', xx, hy, P('HolderNutBottom'),
                         P('HolderNutDepth'), P('HolderNutAF'))
            # Native hex prism: flats lie along Y, preserving a narrower anchor.
            holes.append(nut)
            entry_y = ('('+hy+') - '+P('HolderAnchorWidth')+'/2 - 0.1 mm' if side > 0
                       else '('+hy+') - 0.1 mm')
            holes.append(box(tag+'InboardNutEntry', P('NutEntryWidth'),
                             P('HolderAnchorWidth')+'/2 + 0.2 mm', P('HolderNutDepth'),
                             '('+xx+') - '+P('NutEntryWidth')+'/2', entry_y,
                             P('HolderNutBottom')))
            holder = cut(tag+'BearingHolder', raw, holes)
            holder.Label = '04 Integrated spring and axlebox — '+tag
            result.append(holder)
    return result
