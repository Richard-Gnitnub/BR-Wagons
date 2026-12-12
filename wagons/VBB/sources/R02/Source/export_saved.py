"""Export the saved native master after ordinary edits; never rebuild geometry.

Run with a Python interpreter able to load FreeCAD, Part and MeshPart.  The
manifest supplies component identities and agreed manufacturing orientations.
Save the edited FCStd first.  Resulting files need the same geometry/fit review.
"""
from pathlib import Path
import sys,json,math
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part,MeshPart
ROOT=Path(__file__).resolve().parents[1]

def main():
    mf=ROOT/'evidence'/'build_manifest.json';data=json.loads(mf.read_text())
    # The release validator separately forces the full graph and checks saved
    # geometry stability. An ordinary recompute here honours saved edits while
    # avoiding a second large Boolean rebuild before meshing the fine detail.
    doc=App.openDocument(str(ROOT/'VBB_R02.FCStd'));doc.recompute()
    cache=ROOT/'evidence'/'render_meshes';cache.mkdir(exist_ok=True)
    def mesh(shape):return MeshPart.meshFromShape(Shape=shape,LinearDeflection=.005,AngularDeflection=math.radians(2),Relative=False)
    for p in data['parts']+data.get('references',[]):
        obj=doc.getObject(p['object_name']);sh=obj.Shape.copy();bb=sh.optimalBoundingBox()
        ap=cache/(p['id']+'_assembly.stl');mesh(sh).write(str(ap));p['assembly_stl']=str(ap.relative_to(ROOT))
        if p.get('reference'):continue
        local=sh.copy();rot=p.get('print_rotation_axis_angle')
        if rot:local.rotate(App.Vector(),App.Vector(*rot[:3]),rot[3])
        pb=local.optimalBoundingBox();t=App.Vector(-pb.Center.x,-pb.Center.y,-pb.ZMin);local.translate(t)
        me=mesh(local);me.write(str(ROOT/p['stl']))
        p.update(volume_mm3=sh.Volume,solids=len(sh.Solids),valid=sh.isValid(),triangles=me.CountFacets,
                 bbox=[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax],print_translation=[t.x,t.y,t.z])
        print('EXPORTED',p['id'],me.CountFacets,'triangles',flush=True)
    for i,obj in enumerate(doc.BoughtComponents.Group):
        if hasattr(obj,'Shape') and not obj.Shape.isNull():mesh(obj.Shape).write(str(cache/('bought_envelope_%02d.stl'%i)))
    Part.export([doc.getObject(p['object_name']) for p in data['parts'] if not p.get('coupon')],str(ROOT/'exports'/'VBB_R02_assembled.step'))
    data['export_basis']='Saved native document; optimal exact CAD bounds for Z0 placement; no builder reconstruction.'
    data['exports_pending']=False
    mf.write_text(json.dumps(data,indent=2))
    # The render-only duplicates are deliberately kept outside print folders.
    for pattern in ('*_assembly.stl','bought_envelope_*.stl'):
        for p in (ROOT/'exports').glob(pattern):p.unlink()
    (cache/'READ_ME.txt').write_text('INTERNAL RENDER GEOMETRY ONLY. These files preserve assembled positions and include bought-part references. Use exports/resin and exports/fdm for printing.\n')
    print('EXPORTED_SAVED_NATIVE',len(data['parts']),'print files;',len(data.get('references',[])),'metal references',flush=True)

if __name__=='__main__':main()
