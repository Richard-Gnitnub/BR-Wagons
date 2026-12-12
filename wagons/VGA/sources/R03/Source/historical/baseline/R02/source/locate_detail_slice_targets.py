#!/usr/bin/env python3
"""Locate R02 layer-review windows from actual native features and print transforms.

This read-only helper produces review targets; it neither exports geometry nor
claims that a feature survives slicing. review_detail_slicing.py reads actual
G-code at the nearest layer and the resulting views require inspection.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys
sys.path.append('/usr/lib/freecad/lib')
import FreeCAD as App
import Part


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--layer-height',type=float,default=.08,
                        help='Model layer height; nozzle Z is half a layer above the geometric slice plane')
    args=parser.parse_args(); root=args.root.resolve()
    model=root/'CAD/VGA_Native_R02.FCStd'
    digest=hashlib.sha256(model.read_bytes()).hexdigest()
    manifest=json.loads((root/'parts_manifest.json').read_text())
    if digest!=manifest['native_source_sha256']:
        raise RuntimeError('Native file differs from the exported model')
    parts={r['name']:r for r in manifest['parts']+manifest['fit_coupons']}
    doc=App.openDocument(str(model)); doc.recompute()

    def box(part,features):
        row=parts[part]
        rotation=App.Rotation(*row['print_rotation_quaternion_xyzw'])
        translation=App.Vector(*row['print_translation_mm'])
        points=[]; evidence=[]
        for name in features:
            obj=doc.getObject(name)
            if obj is None: raise KeyError(name)
            bb=Part.getShape(obj,transform=True).BoundBox
            native=[[bb.XMin,bb.YMin,bb.ZMin],[bb.XMax,bb.YMax,bb.ZMax]]
            evidence.append({'object':name,'native_bounds_mm':native})
            for xyz in itertools.product(*zip(*native)):
                v=rotation.multVec(App.Vector(*xyz))+translation
                points.append([v.x,v.y,v.z])
        limits=[[min(p[k] for p in points) for k in range(3)],
                [max(p[k] for p in points) for k in range(3)]]
        return limits,evidence

    targets=[]
    def add(part,features,title,pad=.5,z_fraction=.5,crop_span=None):
        limits,evidence=box(part,features)
        lo,hi=limits
        plane=lo[2]+z_fraction*(hi[2]-lo[2])
        z=plane+args.layer_height/2
        xlim=[lo[0]-pad,hi[0]+pad]; ylim=[lo[1]-pad,hi[1]+pad]
        if crop_span:
            for axis,span in enumerate(crop_span):
                if span is not None:
                    centre=(lo[axis]+hi[axis])/2
                    if axis==0:xlim=[centre-span/2,centre+span/2]
                    else:ylim=[centre-span/2,centre+span/2]
        targets.append({'name':part,'requested_z_mm':z,'requested_geometry_plane_mm':plane,'title':title,
                        'xlim':xlim,'ylim':ylim,'native_features':evidence,
                        'feature_print_bounds_mm':limits,
                        'print_stl_sha256':parts[part]['print_sha256'],
                        'method':'Native feature bounding boxes transformed by the exact manifest print quaternion and translation. Half the 0.08 mm model layer height is added to locate nozzle Z; actual layer selection is recorded separately.'})

    add('Panel_Right_B',['Panel_Right_B_Rib1_Head_07_L','Panel_Right_B_Rib1_Head_08_L'],
        'Raised rib heads: two adjacent rows',.55)
    add('Panel_Right_B',['Panel_Right_B_RunnerEdge_0','Panel_Right_B_RunnerEdge_1'],
        'Two narrow lower runner edges',.6)
    add('Panel_Right_B',['Panel_Right_B_CentreBead'],
        'Curved centre-joint return',.6,crop_span=(11.,7.))
    upper=targets[-1]['feature_print_bounds_mm'][0][0]
    targets[-1]['xlim']=[upper-.5,upper+11.5]
    # Positive-side upright is a stable object name; use its upper region with
    # the top cross-channel return, whose thin flange is the specific risk.
    limits,evidence=box('End_A',['End_A_CrossChannel4'])
    add('End_A',['End_A_Upright_1'],'End upright and cross-channel return',.5,crop_span=(3.8,6.))
    targets[-1]['requested_geometry_plane_mm']=limits[1][2]-.12
    targets[-1]['requested_z_mm']=limits[1][2]-.12+args.layer_height/2
    targets[-1]['native_features']+=evidence
    add('suspension_AL',['SM_LeafSeamAL1','SM_LeafSeamAL4'],
        'Leaf-pack relief and centre strap',.6,crop_span=(20.,5.5))
    add('suspension_AL',['SM_LinkStrapAL1Back'],
        'Inclined suspension link window',.65)
    targets[-1]['native_features']+=box('suspension_AL',['SM_LinkWindowAL1'])[1]
    add('chassis',['HandbrakeKeeperSlotR'],
        'Handbrake keeper slot',.8)
    add('chassis',['HandbrakeRootLugR','HandbrakePivotR'],
        'Lowered lever root and supporting lug',.7)
    App.closeDocument(doc.Name)
    if hashlib.sha256(model.read_bytes()).hexdigest()!=digest:
        raise RuntimeError('Read-only target inspection altered the model')
    out=root/'validation/r02_detail_slice_targets.json'
    out.write_text(json.dumps({'native_sha256':digest,'targets':targets},indent=2)+'\n')
    print(json.dumps({'targets':len(targets),'file':str(out)},indent=2))


if __name__=='__main__':main()
