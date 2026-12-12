"""Build the BFA-S in stock FreeCAD from the BDA R01 running architecture."""
import argparse
import csv
import json
from pathlib import Path
import sys

import FreeCAD as App

from bfa_conversion import PARAMETERS, conversion, deck_keys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source' / 'donor_bda'))
import body
import bogie
import build_bda
from winch import build_winch
from native import Builder, hide, note, sheet


def positions(pattern):
    centres = [
        '-1.5*Parameters.BilletStationGap', '-0.5*Parameters.BilletStationGap',
        '0.5*Parameters.BilletStationGap', '1.5*Parameters.BilletStationGap',
    ]
    deck = 'Parameters.DeckTop'
    if pattern == 'bfa_bolster':
        return [('', (x, 0, deck), 0, 'fixed') for x in centres]
    if pattern in ('bfa_end_stake', 'bfa_centre_stake'):
        indexes = (0, 3) if pattern == 'bfa_end_stake' else (1, 2)
        return [('', (centres[i], f'{side}*Parameters.BilletStakePitch/2',
                      f'{deck}+Parameters.BilletBolsterRise'), 0 if side > 0 else 180, 'fixed')
                for i in indexes for side in (-1, 1)]
    if pattern == 'winch':
        x_values = (-80.4, -46.2, -21.2, 21.0, 45.8, 80.4)
        return [('', (f'{side*x} mm', f'{side}*Parameters.BodyWidth/2', f'{deck}-3.40 mm'),
                    0 if side > 0 else 180, 'fixed')
                for side in (1, -1) for x in x_values]
    if pattern == 'load':
        return [('', (0, 0, deck), 0, 'load')]
    return build_bda.occurrence_positions(pattern)


def donor_components(builder):
    """Keep BD006C structural and running definitions; construct revised flooring."""
    b = builder
    component = body.component
    parts = {'underframe': component(body.structural_frame(b), 'truss', 'FDM', explode=(0, 0, -5))}
    tiles = [
        ('deck_left', '-$HeadstockLength/2+1.65 mm', '-34.70 mm-$DeckTileGap/2', -101, -35, (0,)),
        ('deck_centre', '-34.70 mm+$DeckTileGap/2', '34.70 mm-$DeckTileGap/2', -33, 34, (1, 2)),
        ('deck_right', '34.70 mm+$DeckTileGap/2', '$HeadstockLength/2-1.65 mm', 35, 102, (3,)),
    ]
    special = [-83.661, -27.887, 27.887, 83.661]
    for index, (key, left, right, start, stop, stations) in enumerate(tiles):
        joints = []
        for half in range(2):
            for line in range(24):
                x = start + .95 + line * 2.96 + .37 * half
                if x < stop - .35 and all(abs(x - station) > 1.94 for station in special):
                    joints.append((f'{x:.5f} mm', bool(half)))
        plank = body.deck_tile(b, f'DeckTile{index + 1}', left, right, joints)
        plank = deck_keys(b, f'BfaDeckTile{index + 1}', plank, stations, body.compound)
        parts[key] = component(plank, 'timber', explode=((index - 1) * 8, 0, 7),
                               evidence='BD006C planked floor carried forward. Hidden conversion key pockets are model features.')
    structure = [
        ('solebar', body.solebar(b, 'B'), 'bfa_frame', 12, -1),
        ('outer_truss', body.truss(b, 'OuterTruss', '$BodyWidth/2-0.96 mm', .60), 'truss', 10, -5),
        ('inner_truss', body.truss(b, 'InnerTruss', '7.17 mm', .61, 2.67), 'iron', 5, -5),
    ]
    for key, obj, colour, offset, down in structure:
        parts[key + '_half'] = component(obj, colour, pattern='diagonal', explode=(5, offset, down))
        other = body.mirror(b, obj.Name + 'Handed', obj, (0, 1, 0))
        parts[key + '_half_handed'] = component(other, colour, pattern='diagonal', explode=(5, -offset, down))
    parts['headstock'] = component(body.headstock(b), 'bfa_frame', pattern='end', explode=(11, 0, 0))
    parts['buffer'] = component(body.buffer(b), 'iron', pattern='buffer', explode=(16, 6, 1))
    parts['load_winch'] = component(build_winch(b), 'iron', pattern='winch', explode=(0, 8, -2),
                                    evidence='BF002A Issue 2 specifies twelve load-tensioning winches. X positions estimated from elevation, opposing side inferred.')
    parts.update(body.end_equipment(b))
    parts.update(body.brakes(b))
    brake = parts['handbrake_lever']
    brake['pattern'] = 'one'
    other = body.mirror(b, brake['object'].Name + 'Opposite', brake['object'], (0, 1, 0))
    parts['handbrake_lever_opposite'] = component(other, brake['colour'], explode=(1, -12, -4))
    parts.update(body.coupling(b))
    parts.update(body.add_coupons(b))
    build_bda.add_bogies(b, parts, bogie.build_native, bogie.coupon_shapes)
    return parts


def build(root, identity):
    doc = App.newDocument('BR_BFA_R01')
    doc.Label = 'BR BFA R01 · ' + identity['display']
    info = build_bda.make_group(doc, 'ProjectRecord', '00 Identity, datums and editing')
    note(info, 'Prototype', identity['description'])
    note(info, 'Datums', 'OO 1:76.2. Millimetres. X longitudinal, +X to the hand-lever End B. Y transverse, Z above rail top.')
    note(info, 'Editing', 'Edit yellow spreadsheet cells and recompute. The arrangements use same-document links. Show Removable Load alongside Assembled for the loaded configuration.')
    note(info, 'PhysicalTrials', 'NOT RUN. Use fit coupons and the assembly guide before committing running hardware.')
    donor_rows = [row for row in body.PARAMETER_ROWS if row[0] not in {
        'BolsterCentreGap', 'BolsterOuterGap', 'BolsterWidth', 'BolsterLength', 'BolsterRise', 'BolsterCapRise', 'StakePitch',
        'StakeRise',
    }]
    donor_rows.extend(PARAMETERS)
    rows = donor_rows + list(bogie.PARAMETER_ROWS)
    parameters = sheet(doc, 'Parameters', rows, '01 Prototype dimensions and fit allowances')
    history = build_bda.make_group(doc, 'Construction', '08 Native feature history')
    builder = Builder(doc, history, parameters)
    body.PALETTE.update({
        'bfa_frame': tuple(identity.get('frame_rgb', [.36, .16, .12])),
        'bfa_bolster': (.32, .195, .14),
        'bfa_stake': (.28, .17, .12),
        'bar_steel': (.32, .365, .39),
        'bolster_timber': (.43, .335, .22),
    })
    print('Rebuilding BDA running gear and BFA deck', flush=True)
    parts = donor_components(builder)
    print('Building native steel-bar conversion', flush=True)
    parts.update(conversion(builder, body))
    for row in parts.values():
        row['rgb'] = list(body.PALETTE[row['colour']])
    records, scenes = build_bda.author_links(doc, builder, parts, positions)
    doc.recompute()
    for obj in history.Group:
        hide(obj)
    for row in records:
        obj = doc.getObject(row['name'])
        hide(obj)
        if App.GuiUp:
            # Stock Boolean view providers inherit upstream face colours during
            # the first recompute. Set the intended finish on the final shape.
            obj.ViewObject.ShapeColor = tuple(row['rgb'])
    for scene in ('exploded', 'bogie', 'coupons'):
        for occurrence in scenes[scene]:
            hide(doc.getObject(occurrence['name']))
    for row in scenes['loaded']:
        if row['group'] == 'load':
            hide(doc.getObject(row['name']))
    errors = [obj.Name for obj in doc.Objects if 'Invalid' in obj.State or 'Error' in obj.State]
    for row in records:
        s = doc.getObject(row['name']).Shape
        if s.isNull() or not s.Solids or not s.isValid() or s.Volume <= 0:
            errors.append(row['id'])
        elif row['process'] in ('FDM', 'RESIN') and len(s.Solids) != 1:
            errors.append(f"{row['id']}: {len(s.Solids)} disconnected solids")
    if errors:
        raise ValueError(f'Native construction errors {errors}')
    if App.GuiUp:
        import FreeCADGui as Gui
        view = Gui.activeDocument().activeView()
        if view is not None:
            view.viewAxonometric()
            view.fitAll()
    (root / 'native').mkdir(parents=True, exist_ok=True)
    (root / 'records').mkdir(parents=True, exist_ok=True)
    path = root / 'native' / 'BR_BFA_R01.FCStd'
    doc.saveAs(str(path))
    (root / 'records' / 'native-manifest.json').write_text(json.dumps(
        {'components': records, 'arrangements': scenes, 'identity': identity}, indent=2) + '\n')
    with (root / 'records' / 'dimensions-parameters.csv').open('w', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['parameter', 'nominal_setting', 'evidence', 'function', 'evaluated'])
        writer.writerows([*row, str(getattr(parameters, row[0]))] for row in rows)
    print(f'{len(doc.Objects)} native objects, {len(records)} valid component definitions', flush=True)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT)
    parser.add_argument('--identity', type=Path, default=ROOT / 'source' / 'identity.json')
    parser.add_argument('--gui', action='store_true')
    args = parser.parse_args()
    if args.gui and not App.GuiUp:
        import FreeCADGui as Gui
        Gui.showMainWindow()
    build(args.output.resolve(), json.loads(args.identity.read_text()))


if __name__ == '__main__':
    main()
