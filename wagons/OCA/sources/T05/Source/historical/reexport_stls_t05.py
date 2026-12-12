"""Re-tessellate the saved final CAD without changing its geometry or views."""
from pathlib import Path
import sys,json
sys.path.extend(['/usr/lib/freecad-python3/lib','/usr/lib/freecad/Mod'])
import FreeCAD as A, MeshPart
ROOT=Path(__file__).resolve().parent
manifest=json.loads((ROOT/'build_manifest.json').read_text())
doc=A.openDocument(str(ROOT/(manifest['document']+'.FCStd')))
exports=[]
for index,name in enumerate(manifest['printed_parts'],1):
    obj=doc.getObject(name)
    sh=obj.Shape.copy()
    if len(sh.Solids)!=1 or not sh.isValid(): raise ValueError('Not one valid solid: '+name)
    rot=None
    if name in ('MainFrame','FixedCarrier','RockingCarrier'): rot=((1,0,0),180)
    elif 'BearingHolder' in name or name.startswith('Solebar'): rot=((1,0,0),90 if 'Left' in name else -90)
    elif name in manifest['door_parts']+manifest['stanchion_parts']: rot=((1,0,0),90 if sh.BoundBox.Center.y>0 else -90)
    elif name in manifest['end_parts']: rot=((0,1,0),-90 if sh.BoundBox.Center.x>0 else 90)
    if rot: sh.rotate(A.Vector(0,0,0),A.Vector(*rot[0]),rot[1])
    bb=sh.BoundBox
    sh.translate(A.Vector(-bb.XMin,-bb.YMin,-bb.ZMin))
    mesh=MeshPart.meshFromShape(Shape=sh,LinearDeflection=0.012,AngularDeflection=0.20,Relative=False)
    filename='%02d_%s.stl'%(index,name)
    mesh.write(str(ROOT/'STL'/filename))
    exports.append({'file':filename,'triangles':mesh.CountFacets,'bounds_mm':[round(sh.BoundBox.XLength,4),round(sh.BoundBox.YLength,4),round(sh.BoundBox.ZLength,4)]})
    print(name,mesh.CountFacets,flush=True)
manifest['stl_exports']=exports
manifest['mesh_settings']={'linear_deflection_mm':0.012,'angular_deflection_rad':0.20,'relative':False}
(ROOT/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
A.closeDocument(doc.Name)
print('T05_STL_REEXPORT_COMPLETE',sum(e['triangles'] for e in exports),flush=True)
