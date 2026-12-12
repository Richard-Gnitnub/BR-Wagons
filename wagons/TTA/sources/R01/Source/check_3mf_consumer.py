#!/usr/bin/env python3
import sys,json
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad/lib')
import FreeCAD as A,Mesh
ROOT=Path(__file__).resolve().parents[1]
metadata=json.loads((ROOT/'evidence/3mf_validation.json').read_text())
records=[]
for row in metadata:
 path=ROOT/'3MF'/row['file']
 expected=sum(o['triangles'] for o in row['objects'])
 try:
  mesh=Mesh.Mesh(str(path));b=mesh.BoundBox
  records.append({'file':path.name,'reader':'FreeCAD 1.0.0 Mesh.Mesh','expected_facets_all_physical_instances':expected,'actual_facets':mesh.CountFacets,'actual_points':mesh.CountPoints,'physical_instance_count':row['build_instances'],'bounds':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],'status':'PASS' if mesh.CountFacets==expected and mesh.CountFacets>0 else 'FAIL','scope':'Actual external-reader import with all physical instance triangle counts, positions and millimetre extents. Geometry only; no slicing or support qualification.'})
 except Exception as exc:
  records.append({'file':path.name,'status':'FAIL','reader':'FreeCAD 1.0.0 Mesh.Mesh','reason':str(exc)})
(ROOT/'evidence/3mf_consumer_import.json').write_text(json.dumps(records,indent=2))
for row in metadata:
 result=next(r for r in records if r['file']==row['file'])
 row['consumer_import']=result['status']
 row['consumer_evidence']='3mf_consumer_import.json'
(ROOT/'evidence/3mf_validation.json').write_text(json.dumps(metadata,indent=2))
print(json.dumps(records,indent=2))
