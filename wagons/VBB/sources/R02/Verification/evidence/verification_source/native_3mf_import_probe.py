import sys,json,hashlib,time
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD,Mesh
r=Path('/workspace/scratch/7d41c1e27b9f/VBB_R02');rows=[]
for p in sorted((r/'exports').glob('*.3mf')):
 print('READ_NATIVE_3MF',p.name,flush=True);t=time.monotonic()
 m=Mesh.Mesh(str(p))
 row={'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'import_method':'FreeCAD Mesh.Mesh(3MF path)','solid':m.isSolid(),'nonmanifolds':m.hasNonManifolds(),'components':m.countComponents(),'points':m.CountPoints,'facets':m.CountFacets,'seconds':time.monotonic()-t}
 print(json.dumps(row),flush=True);rows.append(row)
 del m
 Path('work_vbb_r02/mesh_precision/native_3mf_import.json').write_text(json.dumps(rows,indent=2))
