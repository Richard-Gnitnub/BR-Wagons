"""Re-export the saved native model using its recorded component definitions.

Runs without rebuilding or editing the master. FreeCAD Python is required.
The mesh policy is shared with build_vaa.py. Geometry comparisons and actual
file reopen checks are performed separately by validate_vaa_exports.py.
"""
from pathlib import Path
import sys, json, time, hashlib, math, os
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part, MeshPart
from build_vaa import mesh_settings, mesh_write
ROOT=Path(__file__).resolve().parents[1]


def main():
    start=time.time();master=ROOT/'VAA_R01.FCStd'
    before=hashlib.sha256(master.read_bytes()).hexdigest()
    manifest=json.loads((ROOT/'records/build_manifest.json').read_text())
    d=App.openDocument(str(master));d.recompute()
    rows=manifest['parts']+manifest.get('references',[])
    for row in rows:
        ob=d.getObject(row['object_name']);sh=ob.Shape
        if not sh.isValid() or len(sh.Solids)!=1:raise ValueError('Invalid native component '+row['id'])
        bb=sh.optimalBoundingBox()
        row['volume_mm3']=sh.Volume
        row['bbox']=[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]
        row['valid']=True;row['solids']=1
        lin,ang=mesh_settings(row['id'])
        mesh=mesh_write(sh,ROOT/row['assembly_stl'],lin,ang)
        if not row.get('reference'):
            rotation=row.get('print_rotation_axis_angle')
            placement=App.Placement()
            if rotation:placement.Rotation=App.Rotation(App.Vector(*rotation[:3]),rotation[3])
            local=sh.copy()
            if rotation:local.rotate(App.Vector(),App.Vector(*rotation[:3]),rotation[3])
            bounds=local.optimalBoundingBox()
            row['print_translation']=[-bounds.Center.x,-bounds.Center.y,-bounds.ZMin]
            placement.Base=App.Vector(*row['print_translation'])
            mesh.transform(placement.toMatrix())
            mesh.write(str(ROOT/row['stl']))
            row['triangles']=mesh.CountFacets
            row['meshing']={'linear_mm':lin,'angular_degrees':ang,'relative':False}
        print('EXPORTED',row['id'],mesh.CountFacets,flush=True)
    for i,ob in enumerate([o for o in d.Objects if o.Name.startswith(('BoughtAxle','BoughtWheel','BoughtFlange'))]):
        mesh_write(ob.Shape,ROOT/'exports'/('bought_envelope_%02d.stl'%i),.01,5)
    Part.export([d.getObject(row['object_name']) for row in manifest['parts'] if not row.get('coupon')],str(ROOT/'exports/VAA_R01_Assembly.step'))
    manifest['meshing']={'standard':{'linear_mm':.01,'angular_degrees':5,'relative':False},
        'selective_roof_buffers_ventilators':{'linear_mm':.005,'angular_degrees':2,'relative':False}}
    manifest['export_seconds']=time.time()-start
    manifest['mesh_policy_note']='Whole-body 2-degree trial replaced by standard 0.01 mm / 5 degree mesh for manageable size. Roof and convex buffers retain finer 0.005 mm / 2 degree settings. Native solids unchanged.'
    manifest['exports_pending']=False
    (ROOT/'records/build_manifest.json').write_text(json.dumps(manifest,indent=2))
    App.closeDocument(d.Name)
    after=hashlib.sha256(master.read_bytes()).hexdigest()
    result={'native_sha256_before':before,'native_sha256_after':after,'native_unchanged':before==after,
        'elapsed_seconds':time.time()-start,'scope':'Meshes and STEP exported from saved native definitions. Master unchanged. Current component bounds, volumes and print translations recorded.'}
    (ROOT/'records/mesh_export_record.json').write_text(json.dumps(result,indent=2))
    print('DONE',result,flush=True)


if __name__=='__main__':
    main();sys.stdout.flush();sys.stderr.flush();os._exit(0)
