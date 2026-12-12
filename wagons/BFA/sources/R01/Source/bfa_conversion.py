"""Native profiles, assembly fits and removable billet cargo for BR BFA R01."""

PARAMETERS = [
    ('BilletStationGap', 4250 / 76.2, 'BR BF002A Issue 2', 'Centres of the four level steel bolsters'),
    ('BilletBolsterRise', '=1626 mm/76.2-DeckTop', 'BR BF002A Issue 2', 'Rail top to bolster top is 1626 mm full-size'),
    ('BilletBolsterWidth', 4.25, 'Drawing scaled', 'Fore-aft steel bolster foot, edit 4.0 to 4.6 mm'),
    ('BilletBolsterSpan', '=BodyWidth-0.35 mm', 'Drawing scaled', 'Steel bolster span just inboard of deck edges'),
    ('BilletStakePitch', 1650 / 76.2, 'BR BF002A Issue 2', 'Stanchion spacing gauge interpreted as centre lines'),
    ('BilletStubInside', 1422 / 76.2, 'BR BF002A Issue 2', 'Distance between inner faces of paired stubs'),
    ('BilletStakeRise', '=2438 mm/76.2-DeckTop-BilletBolsterRise', 'BR BF002A Issue 2', 'Total rail-top height is 2438 mm full-size'),
    ('BilletStubRise', 7.5, 'Drawing scaled', 'Height of weld-on inboard stub above the bolster'),
    ('BilletKeyLength', 1.60, 'Engineering', 'Deck locating lug length'),
    ('BilletKeyWidth', 2.05, 'Engineering', 'Deck locating lug transverse width'),
    ('BilletKeyGap', 0.20, 'Engineering', 'Total in each axis across deck key and recess'),
    ('BilletSaddleGap', 0.24, 'Engineering', 'Total longitudinal clearance at removable load saddle'),
    ('BilletSaddleDrop', 1.05, 'Engineering', 'Saddle cheek engagement below bolster top'),
    ('BilletPacking', 0.42, 'Inferred', 'Timber separator thickness above each bolster'),
    ('BilletLoadWidth', 17.70, 'Engineering', 'Long billet pack width, nominal clearance inside stubs is 0.96 mm total'),
    ('BilletLoadHeight', 5.85, 'Engineering', 'Demonstration billet stack height'),
    ('BilletLoadLength', 183., 'Engineering', 'Demonstration length above all four bolster stations'),
]


def _centre(index):
    return f"{(-1.5, -.5, .5, 1.5)[index]}*$BilletStationGap"


def _key_tools(b, name, x, y, z, gap, depth):
    extra = f'({gap})'
    length = f'$BilletKeyLength+{extra}'
    width = f'$BilletKeyWidth+{extra}'
    return b.box(name, length, width, depth, f'({x})-({length})/2',
                 f'({y})-({width})/2', z)


def deck_keys(b, name, plank, stations, compound):
    holes = [_key_tools(b, f'{name}Pocket{i}_{j}', _centre(i), str(y) + ' mm',
                        '$DeckTop-0.70 mm', '$BilletKeyGap', 0.73)
             for i in stations for j, y in enumerate((-10.4, 10.4))]
    return b.cut(name, plank, compound(b, name + 'KeyPockets', holes))


def _bolster(b, body, name, rise):
    span = '$BilletBolsterSpan'
    width = '$BilletBolsterWidth'
    weldment = [
        b.box(name + 'Foot', width, span, .44, f'-{width}/2', f'-{span}/2', 0),
        b.box(name + 'BearingFlange', width, span, .52, f'-{width}/2',
              f'-{span}/2', f'{rise}-0.52 mm'),
        b.box(name + 'Web', 1.45, f'{span}-0.30 mm', f'{rise}-0.85 mm',
              -.725, f'-{span}/2+0.15 mm', .40),
    ]
    for j, y in enumerate((-10.4, 10.4)):
        weldment.append(_key_tools(b, f'{name}DeckKey{j}', '0 mm', f'{y} mm', -.58,
                                  '0 mm', .62))
    for j, y in enumerate((-12.3, -7.2, 7.2, 12.3)):
        section = [
            (f'-{width}/2+0.22 mm', .40), (f'{width}/2-0.22 mm', .40),
            (1.08, f'{rise}-0.50 mm'), (-1.08, f'{rise}-0.50 mm'),
        ]
        weldment.append(body.extruded(b, f'{name}WebStiffener{j}', section,
                                      y + .32, .64))
    cutters = []
    for j, side in enumerate((-1, 1)):
        pitch = f'{side}*$BilletStakePitch/2'
        weldment.append(b.box(f'{name}SocketForging{j}', 2.52, 2.28, 2.05,
                             -1.26, f'{pitch}-1.14 mm', f'{rise}-2.05 mm'))
        cutters.append(b.cyl(f'{name}SocketBore{j}', '($StakeDiameter+$StakeClearance)/2',
                             1.74, 0, pitch, f'{rise}-1.70 mm'))
        for k, x in enumerate((-.84, .84)):
            weldment.append(b.cyl(f'{name}SocketFastener{j}_{k}', .145, .13, x,
                                  f'{pitch}+0.87 mm', f'{rise}-0.13 mm'))
    blank = b.fuse(name + 'Weldment', weldment)
    return b.cut(name, blank, body.compound(b, name + 'SocketTools', cutters))


def _stake(b, body):
    peg = b.cyl('BilletStakePeg', '$StakeDiameter/2', 1.43, 0, 0, -1.35)
    channel = body.extruded(b, 'BilletStakeTaper',
                            [(-.59, 0), (.59, 0), (.51, '$BilletStakeRise-0.56 mm'),
                             (.25, '$BilletStakeRise'), (-.35, '$BilletStakeRise'),
                             (-.52, '$BilletStakeRise-0.36 mm')], .49, .98)
    foot = b.box('BilletStakeFoot', 1.35, 1.30, .38, -.675, -.65, 0)
    flange = b.box('BilletStakeFlange', .25, .23, '$BilletStakeRise-0.75 mm', -.53,
                   .44, .30)
    end_stake = b.fuse('BilletEndStake', [peg, channel, foot, flange])
    inside = '($BilletStubInside-$BilletStakePitch)/2'
    stub = b.box('BilletCentreStubWeb', .81, f'-({inside})-0.26 mm', '$BilletStubRise',
                 -.405, inside, .34)
    weld = b.box('BilletCentreStubWeld', 1.12, .44, '$BilletStubRise-0.35 mm',
                 -.56, -.62, .46)
    centre = b.fuse('BilletCentreStake', [end_stake, stub, weld])
    return end_stake, centre


def _load_layer(b, body, name, z, height):
    width = '$BilletLoadWidth'
    length = '$BilletLoadLength'
    start = f'-{length}/2'
    base = b.box(name + 'BilletBlock', length, width, height, start, f'-{width}/2', z)
    cutters = []
    for j in range(1, 6):
        y = f'({j}/6-0.5)*{width}-0.09 mm'
        cutters.append(b.box(f'{name}TopJoint{j}', f'{length}+0.04 mm', .18, .62,
                             f'{start}-0.02 mm', y, f'({z})+({height})-0.59 mm'))
        for end, x in enumerate((f'{start}-0.02 mm', f'{length}/2-0.54 mm')):
            cutters.append(b.box(f'{name}EndVertical{j}_{end}', .56, .18,
                                 f'({height})+0.04 mm', x, y, f'({z})-0.02 mm'))
    level = f'({z})+({height})/2-0.075 mm'
    for end, x in enumerate((f'{start}-0.02 mm', f'{length}/2-0.58 mm')):
        cutters.append(b.box(f'{name}EndHorizontal{end}', .60,
                             f'{width}+0.04 mm', .15, x, f'-{width}/2-0.02 mm', level))
    for side, y in enumerate((f'-{width}/2-0.02 mm', f'{width}/2-0.26 mm')):
        cutters.append(b.box(f'{name}SideJoint{side}', f'{length}+0.04 mm', .28,
                             .15, f'{start}-0.02 mm', y, level))
    return b.cut(name + 'Bars', base, body.compound(b, name + 'BilletJointTools', cutters))


def _packing_and_keepers(b, body, name, position, z, keeper):
    length = '$BilletBolsterWidth+1.90 mm'
    width = '$BilletLoadWidth'
    packing = b.box(name + 'Timber', length, width, '$BilletPacking', f'({position})-({length})/2',
                    f'-{width}/2', z)
    if not keeper:
        return packing
    cheeks = [packing]
    for side in (-1, 1):
        x = (f'({position})+($BilletBolsterWidth+$BilletSaddleGap)/2' if side > 0 else
             f'({position})-($BilletBolsterWidth+$BilletSaddleGap)/2-0.62 mm')
        cheeks.append(b.box(f'{name}Saddle{side + 1}', .62, 4.2,
                            '$BilletSaddleDrop+0.07 mm', x, -2.1,
                            f'({z})-$BilletSaddleDrop'))
    return b.fuse(name + 'TimberSaddle', cheeks)


def _bands(b, body, name, stations, z, height):
    # Thin material guides go in STEP and the render. Make from foil for printing.
    parts = []
    for i, x in enumerate(stations):
        parts.append(b.box(f'{name}Strip{i}', .58, '$BilletLoadWidth+0.20 mm', .10,
                           x, '-$BilletLoadWidth/2-0.10 mm', f'({z})+({height})'))
        for s, y in enumerate(('-$BilletLoadWidth/2-0.10 mm', '$BilletLoadWidth/2')):
            parts.append(b.box(f'{name}Return{i}_{s}', .58, .10, f'({height})+0.03 mm',
                               x, y, f'({z})'))
    return body.compound(b, name + 'FoilReferences', parts)


def _load(b, body):
    item = body.component
    rise = '$BilletBolsterRise'
    z = f'{rise}+$BilletPacking'
    height = '$BilletLoadHeight'
    steel = _load_layer(b, body, 'LongBillet', z, height)
    result = {
        'billets': item(steel, 'bar_steel', pattern='load'),
        'bands': item(_bands(b, body, 'BilletBands', (-67, -22, 20, 66), z, height),
                      'straps', 'WIRE', pattern='load'),
    }
    for i in range(4):
        pack = _packing_and_keepers(b, body, f'Packing{i + 1}', _centre(i), rise, i in (1, 2))
        result[f'packing_{i + 1}'] = item(pack, 'bolster_timber', pattern='load')
    return result


def _coupons(b, body):
    item = body.component
    tile = b.box('BilletFitTile', 33., 15., 2.35, 0, 0, 0)
    bores = []
    for i, (x, delta) in enumerate(zip((6, 16.5, 27), (-.08, 0, .08))):
        bores.append(_key_tools(b, f'BilletCouponKey{i}', f'{x} mm', '4 mm', 1.65,
                                f'$BilletKeyGap+({delta} mm)', .74))
        bores.append(b.cyl(f'BilletCouponSocket{i}',
                           f'($StakeDiameter+$StakeClearance+({delta} mm))/2',
                           1.74, x, 11, .65))
    drilled = b.cut('BilletDeckStakeCoupon', tile, body.compound(b, 'BilletFitTileVoids', bores))
    key = _key_tools(b, 'BilletGaugeKey', '2.50 mm', '2.50 mm', 0, '0 mm', .62)
    hand = b.box('BilletKeyGrip', 5., 5., 2.2, 0, 0, .58)
    key = b.fuse('BilletDeckKeyCoupon', [key, hand])
    bow = _packing_and_keepers(b, body, 'BilletSaddleSample', '0 mm', '1.20 mm', True)
    gauge = b.box('BilletSaddleBolsterGauge', '$BilletBolsterWidth', 9.6, 2.2,
                  '-$BilletBolsterWidth/2', -4.8, 0)
    return {
        'billet_deck_stake_coupon': item(drilled, 'bfa_bolster', pattern='coupon'),
        'billet_deck_key_coupon': item(key, 'bfa_bolster', pattern='coupon'),
        'billet_saddle_coupon': item(bow, 'bolster_timber', pattern='coupon'),
        'billet_saddle_bolster_coupon': item(gauge, 'bfa_bolster', pattern='coupon'),
    }


def conversion(b, body):
    item = body.component
    end, centre = _stake(b, body)
    result = {
        'billet_bolster': item(_bolster(b, body, 'BilletBolster', '$BilletBolsterRise'),
                              'bfa_bolster', pattern='bfa_bolster', explode=(0, 0, 13)),
        'billet_end_stake': item(end, 'bfa_stake', pattern='bfa_end_stake', explode=(0, 0, 20)),
        'billet_centre_stake': item(centre, 'bfa_stake', pattern='bfa_centre_stake', explode=(0, 0, 20)),
    }
    result.update(_load(b, body))
    result.update(_coupons(b, body))
    for component_id, row in result.items():
        if 'coupon' in component_id:
            row['evidence'] = 'Engineering gauge for model-only fit. Physical trial pending.'
        elif row.get('pattern') == 'load':
            row['evidence'] = 'Dated billet traffic and BR loading comparator. Exact bar section, packing and strap routing inferred.'
        else:
            row['evidence'] = 'BF002A conversion geometry. See prototype evidence and unresolved dimensions in records.'
    return result
