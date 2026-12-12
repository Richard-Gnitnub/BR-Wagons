#!/usr/bin/env python3
"""Read native features to locate actual exported-mesh diagnostic windows.

This locator does not generate printer layers or claim feature printability.
It uses the exact export quaternion and translation, in millimetres.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys
try:
    import FreeCAD as App
except ImportError:
    sys.path.append('/usr/lib/freecad/lib')
    import FreeCAD as App
import Part


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args(); root = args.root.resolve()
    manifest = json.loads((root/'parts_manifest.json').read_text())
    model = root/'CAD/VGA_Native_R03.FCStd'; original_sha = sha(model)
    if original_sha != manifest['native_source_sha256']:
        raise RuntimeError('Native file differs from the current exported model')
    rows = {r['name']: r for r in manifest['parts']+manifest['fit_coupons']}
    doc = App.openDocument(str(model)); doc.recompute()
    targets = []

    def add(part, features, title, pad=.6, crop_span=None, fraction=.5):
        row = rows[part]
        rotation = App.Rotation(*row['print_rotation_quaternion_xyzw'])
        shift = App.Vector(*row['print_translation_mm'])
        points = []; evidence = []
        for name in features:
            obj = doc.getObject(name)
            if obj is None: raise KeyError(name)
            shape = Part.getShape(obj, transform=True); b = shape.BoundBox
            box = [[b.XMin,b.YMin,b.ZMin],[b.XMax,b.YMax,b.ZMax]]
            evidence.append({'object': name, 'native_bounds_mm': box,
                             'native_volume_mm3': shape.Volume})
            for xyz in itertools.product(*zip(*box)):
                p = rotation.multVec(App.Vector(*xyz))+shift
                points.append([p.x,p.y,p.z])
        lo = [min(p[k] for p in points) for k in range(3)]
        hi = [max(p[k] for p in points) for k in range(3)]
        limits = [[lo[k]-pad,hi[k]+pad] for k in range(2)]
        if crop_span:
            for k, span in enumerate(crop_span):
                if span is not None:
                    centre = (lo[k]+hi[k])/2
                    limits[k] = [centre-span/2,centre+span/2]
        targets.append({'name':part,'title':title,'native_features':evidence,
            'requested_geometry_plane_mm':lo[2]+fraction*(hi[2]-lo[2]),
            'feature_print_bounds_mm':[lo,hi],'xlim':limits[0],'ylim':limits[1],
            'print_stl_sha256':row['print_sha256'],
            'method':'Native feature bounds transformed by the exact delivered-STL rotation and translation. Geometric plane, not nozzle or exposure Z.'})

    add('Panel_Right_B',['Panel_Right_B_Rib1_Head_07_L'],
        'R03 rib fastener and surrounding face',.65)
    add('Panel_Right_B',['Panel_Right_B_RunnerEdge_0','Panel_Right_B_RunnerEdge_1'],
        'Two lower runner edges',.6,(7.,4.))
    add('Panel_Right_B',['Panel_Right_B_CentreBead'],
        'Centre-joint bead and panel',.6,(8.,8.))
    add('Panel_Right_B',['Panel_Right_B_ShoulderCrease'],
        'Upper panel shoulder and crease',.6,(12.,8.))
    add('Fixed_Roof',['FixedRoofShell'],'Curved roof skin',.6,(12.,31.))
    add('End_A',['End_A_CrossChannel4'],'End cross-channel section',.6,(12.,5.))
    add('suspension_AL',['SM_LeafSeamAL2'],'Leaf-pack relief',.6,(18.,6.))
    add('suspension_AL',['SM_LinkWindowAL1'],'Suspension link opening',.8)
    add('suspension_AL',['SM_BearingSeatAL'],'Bearing seat opening',.8)
    add('chassis',['HandbrakeKeeperSlotR'],'Handbrake keeper slot',.8)
    add('Buffer_A_L',[rows['Buffer_A_L']['object_name']], 'Buffer head and shank',.5)
    if 'Resin_Fastener_Matrix' in rows:
        add('Resin_Fastener_Matrix',['ResinMatrixHead_2_1_L'],
            'Coupon head: 0.20 mm diameter / 0.10 mm relief',.55)
        add('Resin_Fastener_Matrix',['ResinMatrixHead_0_0_L'],
            'Smallest trial head: 0.15 mm diameter / 0.06 mm relief',.55)
    if 'Resin_Groove_Channel_Matrix' in rows:
        add('Resin_Groove_Channel_Matrix',['ResinGroove_2'],
            'Coupon groove: 0.15 mm width / 0.15 mm depth',.5,(4.,1.7))
        add('Resin_Groove_Channel_Matrix',['ResinChannel_2_L'],
            'Coupon channel wall: 0.25 mm thickness',.5,(4.,2.))
    App.closeDocument(doc.Name)
    if sha(model) != original_sha:
        raise RuntimeError('Read-only target inspection altered the native file')
    out = root/'validation/resin_section_targets.json'
    out.write_text(json.dumps({'native_sha256':original_sha,'source_unchanged':True,
        'targets':targets,'scope':'Native feature location only; raster results are separate.'},indent=2)+'\n')
    print(json.dumps({'targets':len(targets),'file':str(out)},indent=2))


if __name__ == '__main__': main()
