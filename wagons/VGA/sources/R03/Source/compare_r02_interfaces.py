#!/usr/bin/env python3
"""Measure preservation of accepted R02 principal and bought-part interfaces.

Reads both saved native files without construction helpers or saving either.
Detail surfaces may change. The named mechanical datums and their actual
construction geometry must remain at the accepted positions and dimensions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
try:
    import FreeCAD as App
except ImportError:
    sys.path.append('/usr/lib/freecad/lib')
    import FreeCAD as App
import Part


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def number(v):
    return float(v.Value) if hasattr(v, 'Value') else float(v)


def metric(obj):
    s = Part.getShape(obj, transform=True)
    b = s.BoundBox
    return {'valid': s.isValid(), 'volume_mm3': s.Volume,
            'bounds_mm': [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument('--baseline', type=Path, default=root / 'baseline/R02/CAD/VGA_Native_R02.FCStd')
    parser.add_argument('--model', type=Path, default=root / 'CAD/VGA_Native_R03.FCStd')
    parser.add_argument('--out', type=Path, default=root / 'validation/r02_interface_preservation.json')
    args = parser.parse_args()
    before_hashes = [sha(args.baseline), sha(args.model)]
    a, b = [App.openDocument(str(p.resolve())) for p in [args.baseline, args.model]]
    a.recompute(); b.recompute()
    controls = {
        'D': ['HeadstockLength', 'BodyWidth', 'BodyHeight', 'Wheelbase', 'FloorZ', 'BufferZ', 'BufferSpacing', 'BufferProjection', 'BufferHeadDiameter', 'RoofOverhang'],
        'Fit': ['PanelWall', 'EndWall', 'RoofWall', 'DeckThickness', 'FitGap', 'JointGap', 'WheelDiameter', 'AxleLength', 'AxleDiameter', 'BackToBack', 'WheelWidth', 'FlangeDepth', 'BearingSeatDiameter', 'BearingSeatDepth', 'BearingCarrierGap', 'BufferBore', 'M2Clearance', 'M16Clearance', 'CouplingWidth', 'CouplingHeight', 'CouplingLength', 'CouplingCeiling', 'CouplingSetback', 'CouplingPivotInset', 'BallastLength', 'BallastWidth', 'BallastDepth'],
    }
    controls_rows = []
    for name, props in controls.items():
        for prop in props:
            old = number(getattr(a.getObject(name), prop)); new = number(getattr(b.getObject(name), prop))
            controls_rows.append({'object': name, 'property': prop, 'R02_mm': old, 'R03_mm': new, 'difference_mm': new-old, 'pass': abs(new-old) < 1e-8})
    names = ['SM_BearingSeat' + s for s in ['AL', 'AR', 'BL', 'BR']]
    names += ['End_' + end + '_BufferHole' + side for end in ['A', 'B'] for side in ['__1', '_1']]
    names += ['End_' + end + '_RoofSocket' + side for end in ['A', 'B'] for side in ['__1', '_1']]
    names += ['UF_EndMountHole' + x + y for x in ['m1', '1'] for y in ['m1', '1']]
    names += ['SM_FixHole' + location + side for location in ['AL', 'AR', 'BL', 'BR'] for side in ['m1', '1']]
    names += ['CouplingSocketVoid', 'CouplingPivotVoid', 'CouplingPivotFixHolem1', 'CouplingPivotFixHole1', 'BallastWellVoid', 'BallastFixHolem1', 'BallastFixHole1', 'BallastLidHolem1', 'BallastLidHole1']
    geometry = []
    for name in names:
        old_obj = a.getObject(name); new_obj = b.getObject(name)
        if old_obj is None or new_obj is None:
            geometry.append({'object': name, 'pass': False, 'error': 'Named native interface geometry absent'})
            continue
        old = metric(old_obj); new = metric(new_obj)
        maximum = max(abs(x-y) for x, y in zip(old['bounds_mm'], new['bounds_mm']))
        volume = abs(old['volume_mm3']-new['volume_mm3'])
        geometry.append({'object': name, 'R02': old, 'R03': new, 'maximum_bounds_difference_mm': maximum, 'volume_difference_mm3': volume,
                         'pass': new['valid'] and maximum < 1e-7 and volume < 1e-6})
    for doc in [a, b]:
        App.closeDocument(doc.Name)
    unchanged = before_hashes == [sha(args.baseline), sha(args.model)]
    passed = unchanged and all(r['pass'] for r in controls_rows + geometry)
    report = {'status': 'PASS' if passed else 'FAIL', 'source_files_unchanged': unchanged,
              'baseline_sha256': before_hashes[0], 'R03_sha256': before_hashes[1],
              'controls': controls_rows, 'actual_interface_geometry': geometry,
              'scope': 'Preserved principal controls plus named bearing, buffer, fixing, roof and coupling interface geometry. Final whole-component clash/clearance checks are separate. No physical fit claim.'}
    args.out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': report['status'], 'control_count': len(controls_rows), 'interface_geometry_count': len(geometry), 'source_files_unchanged': unchanged}, indent=2))
    if not passed:
        raise RuntimeError('Accepted interface changed; inspect ' + str(args.out))


if __name__ == '__main__':
    main()
