"""Measure the saved master, test native edits and compare an independent rebuild."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations
import json
from math import isclose
from pathlib import Path

import FreeCAD as App
import Part  # Register stock objects before opening the document.
import Sketcher


MODEL = Path('native/BR_BFA_R01.FCStd')
MANIFEST = Path('records/native-manifest.json')
KNOWN_CONTACTS = {
    frozenset(('brake_rods', 'handbrake_lever')): (.05, 'Trim wire into lever boss.'),
    frozenset(('brake_rods', 'handbrake_lever_opposite')): (.05, 'Trim wire into lever boss.'),
    frozenset(('buffer', 'headstock')): (.013, 'Donor decorative fastener and buffer foot seat.'),
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def box(shape):
    return shape.optimalBoundingBox(False, False)


def signature(shape):
    b = box(shape)
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax, shape.Volume, len(shape.Solids)]


def check_close(actual, expected, limit=1e-5):
    if not isclose(actual, expected, abs_tol=limit, rel_tol=0):
        raise ValueError(f'Expected {expected:.6f}, got {actual:.6f}')


def valid_geometry(doc, manifest):
    defs = {row['id']: row for row in manifest['components']}
    errors = [o.Name for o in doc.Objects if {'Error', 'Invalid'}.intersection(o.State)]
    for row in defs.values():
        obj = doc.getObject(row['name'])
        shape = obj.Shape
        printable = row['process'] in ('FDM', 'RESIN')
        if shape.isNull() or not shape.isValid() or shape.Volume <= 0 or not shape.Solids:
            errors.append(obj.Name)
        elif printable and len(shape.Solids) != 1:
            errors.append(f'{obj.Name}: {len(shape.Solids)} printable solids')
    for arrangement in manifest['arrangements'].values():
        for row in arrangement:
            obj = doc.getObject(row['name'])
            if obj.TypeId != 'App::Link' or obj.LinkedObject.Name != defs[row['id']]['name']:
                errors.append(row['name'])
    if errors:
        raise ValueError(f'Invalid or disconnected geometry: {errors}')
    return defs


def verify_fit(doc, manifest):
    rows = manifest['arrangements']['loaded']
    fixed = [(r, doc.getObject(r['name']).Shape) for r in rows if r['group'] == 'fixed']
    load = [(r, doc.getObject(r['name']).Shape) for r in rows if r['group'] == 'load']
    unexpected, contacts = [], []
    exact_solids = 0
    for (row_a, a), (row_b, b) in combinations(fixed + load, 2):
        if not a.BoundBox.intersect(b.BoundBox):
            continue
        exact_solids += 1
        volume = a.common(b).Volume
        if volume <= 1e-6:
            continue
        pair = frozenset((row_a['id'], row_b['id']))
        item = dict(a=row_a['name'], b=row_b['name'], volume_mm3=volume)
        allow = KNOWN_CONTACTS.get(pair)
        if allow and volume <= allow[0]:
            contacts.append(item | {'reason': allow[1]})
        else:
            unexpected.append(item)
    # The load, bands and attached timber withdraw as one assembly.
    fixed_shapes = [shape for _, shape in fixed]
    lifts = (.2, .55, 1.10, 2.0, 6.0, 12.0)
    obstructed = []
    for dz in lifts:
        for _, shape in load:
            raised = shape.copy()
            raised.translate(App.Vector(0, 0, dz))
            for obstacle in fixed_shapes:
                if raised.BoundBox.intersect(obstacle.BoundBox) and raised.common(obstacle).Volume > 1e-6:
                    obstructed.append(dz)
    if obstructed:
        unexpected.append(dict(a='billet load during withdrawal', b='static obstacle', lift_mm=obstructed))
    removal = {'lift_probes_mm': lifts, 'status': 'FAIL' if obstructed else 'PASS'}
    p = doc.Parameters
    key_length = doc.BilletBolsterDeckKey0.Length.Value
    key_width = doc.BilletBolsterDeckKey0.Width.Value
    recess_length = doc.BfaDeckTile1Pocket0_0.Length.Value
    recess_width = doc.BfaDeckTile1Pocket0_0.Width.Value
    socket_gap = 2 * (doc.BilletBolsterSocketBore0.Radius.Value - doc.BilletStakePeg.Radius.Value)
    check_close(recess_length - key_length, p.BilletKeyGap.Value)
    check_close(recess_width - key_width, p.BilletKeyGap.Value)
    check_close(socket_gap, p.StakeClearance.Value)
    saddle = box(doc.Packing2Saddle2.Shape).XMin - box(doc.Packing2Saddle0.Shape).XMax
    check_close(saddle - p.BilletBolsterWidth.Value, p.BilletSaddleGap.Value)
    check_close(box(doc.BilletBolsterFoot.Shape).ZMin - box(doc.BilletBolsterDeckKey0.Shape).ZMin, .58)
    steel = box(doc.LongBilletBars.Shape)
    check_close(steel.ZMin - p.BilletBolsterRise.Value, p.BilletPacking.Value)
    stub_gap = p.BilletStakePitch.Value + 2 * box(doc.BilletCentreStubWeb.Shape).YMin
    check_close(stub_gap, p.BilletStubInside.Value)
    stations = [r for r in manifest['arrangements']['assembled'] if r['id'] == 'billet_bolster']
    station_x = sorted(doc.getObject(r['name']).LinkPlacement.Base.x for r in stations)
    for index, x in enumerate(station_x):
        check_close(x, (-1.5+index)*4250/76.2)
        check_close(steel.ZMin, box(doc.getObject(f'Packing{index+1}Timber').Shape).ZMax)
    stakes = [r for r in manifest['arrangements']['assembled'] if r['id'] in {'billet_end_stake', 'billet_centre_stake'}]
    check_close(len(stakes), 8)
    check_close(len([r for r in manifest['arrangements']['assembled'] if r['id']=='load_winch']), 12)
    for row in stakes:
        check_close(box(doc.getObject(row['name']).Shape).ZMax, 2438/76.2)
    return dict(status='FAIL' if unexpected else 'PASS', physical='NOT RUN',
                comparisons=exact_solids, approved_local_contacts=contacts, interference=unexpected,
                ordered_vertical_removal=removal,
                deck_key_mm=[key_length, key_width], deck_key_total_clearance_mm=p.BilletKeyGap.Value,
                stake_diametral_clearance_mm=socket_gap, saddle_total_clearance_mm=p.BilletSaddleGap.Value,
                saddle_engagement_mm=p.BilletSaddleDrop.Value, load_length_mm=steel.XLength,
                load_width_mm=steel.YLength, load_height_mm=steel.ZLength, pack_centre_x_mm=station_x,
                inside_stub_faces_mm=stub_gap, load_total_lateral_clearance_mm=stub_gap-steel.YLength,
                packing_mm=p.BilletPacking.Value)



def edit(doc, alias, measurement, amount):
    p = doc.Parameters
    cell = p.getCellFromAlias(alias)
    value = p.getContents(cell)
    old = measurement()
    baseline = getattr(p, alias).Value
    try:
        p.set(cell, f'{baseline + amount:.9f} mm')
        doc.recompute()
        invalid = [o.Name for o in doc.Objects if {'Error', 'Invalid'}.intersection(o.State)]
        if invalid:
            raise ValueError(f'Edit {alias} creates invalid objects: {invalid}')
        after = measurement()
        for small, large in zip(old, after):
            check_close(large - small, amount)
    finally:
        p.set(cell, value)
        doc.recompute()
    restored = measurement()
    for expected, actual in zip(old, restored):
        check_close(actual, expected)
    return {'parameter': alias, 'before': old, 'edited': after, 'restored': restored, 'status': 'PASS'}


def verify(root, regenerated=None):
    paths = root / MODEL, root / MANIFEST
    manifest = json.loads(paths[1].read_text())
    doc = App.openDocument(str(paths[0]))
    doc.recompute()
    defs = valid_geometry(doc, manifest)
    sha_before = sha(paths[0])
    fit = verify_fit(doc, manifest)
    fit['native_sha256'] = sha_before
    (root / 'records/native-fit.json').write_text(json.dumps(fit, indent=2) + '\n')
    p = doc.Parameters
    headstock = box(doc.HeadstockPlate.Shape)
    check_close(2 * (headstock.XMax), 208)
    check_close(p.BogieCentres.Value, 160)
    buffers = [box(doc.getObject(r['name']).Shape) for r in manifest['arrangements']['assembled'] if r['id'] == 'buffer']
    face_span = max(b.XMax for b in buffers) - min(b.XMin for b in buffers)
    check_close(face_span, 208 + 1040/76.2)
    station_check = edit(doc, 'BilletStationGap', lambda: [
        box(doc.BfaDeckTile1Pocket0_0.Shape).Center.x / -1.5,
        doc.Assembled_billet_bolster_1.LinkPlacement.Base.x / -1.5,
        doc.Exploded_billet_bolster_1.LinkPlacement.Base.x / -1.5,
        box(doc.Packing1Timber.Shape).Center.x / -1.5,
    ], .2)
    gap_check = edit(doc, 'BilletKeyGap', lambda: [
        box(doc.BfaDeckTile1Pocket0_0.Shape).XLength,
        box(doc.BilletCouponKey1.Shape).XLength,
    ], .05)
    saddle_check = edit(doc, 'BilletSaddleGap', lambda: [
        box(doc.Packing2Saddle2.Shape).XMin - box(doc.Packing2Saddle0.Shape).XMax,
        box(doc.BilletSaddleSampleSaddle2.Shape).XMin - box(doc.BilletSaddleSampleSaddle0.Shape).XMax,
    ], .08)
    baseline = {row['name']: signature(doc.getObject(row['name']).Shape) for row in defs.values()}
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(paths[0]))
    doc.recompute()
    valid_geometry(doc, manifest)
    for name, expected in baseline.items():
        for actual, number in zip(signature(doc.getObject(name).Shape), expected):
            check_close(actual, number)
    App.closeDocument(doc.Name)
    result = dict(
        status='PASS', native_sha256=sha_before, manifest_sha256=sha(paths[1]),
        freecad=App.Version()[:3], definitions=len(defs), reopening='PASS',
        scene_links={scene: len(items) for scene, items in manifest['arrangements'].items()},
        manufacturing_processes=dict(Counter(row['process'] for row in defs.values())),
        dimensions_mm=dict(headstocks=208, bogie_centres=160, over_buffer_faces=face_span),
        edits=[station_check, gap_check, saddle_check], physical='NOT RUN',
    )
    (root / 'records/native-verification.json').write_text(json.dumps(result, indent=2) + '\n')
    if regenerated:
        doc = App.openDocument(str(regenerated / MODEL))
        doc.recompute()
        regenerated_manifest = json.loads((regenerated / MANIFEST).read_text())
        valid_geometry(doc, regenerated_manifest)
        if regenerated_manifest != manifest:
            raise ValueError('Rebuild manifest differs from delivered manifest')
        count = 0
        for row in defs.values():
            shape = doc.getObject(row['name']).Shape
            for actual, number in zip(signature(shape), baseline[row['name']]):
                check_close(actual, number)
            count += 1
        App.closeDocument(doc.Name)
        evidence = {'status': 'PASS', 'matched_defs': count, 'exact_manifest_match': True,
                    'native_sha256': sha_before, 'regenerated_sha256': sha(regenerated / MODEL),
                    'method': 'Independent build and reopen. Each definition compared by bounds, volume and solid count.'}
        (root / 'records/regeneration-verification.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps({'fit': fit, 'native': result}, indent=2))
    return fit['status'] == 'PASS'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--regenerated', type=Path)
    opts = parser.parse_args()
    raise SystemExit(0 if verify(opts.root.resolve(), opts.regenerated) else 1)
