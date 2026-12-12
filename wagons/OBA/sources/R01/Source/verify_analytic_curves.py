#!/usr/bin/env python3
"""Inspect curved final native surfaces directly, independently of display meshes."""
from pathlib import Path
from collections import Counter
import argparse,hashlib,json,os,sys
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App,Part
ROOT=Path(__file__).resolve().parents[1]

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--model',type=Path,default=ROOT/'BR_OBA_R01.FCStd');ap.add_argument('--manifest',type=Path,default=ROOT/'records/build_manifest.json');ap.add_argument('--report',type=Path,default=ROOT/'records/independent_curves_final.json');args=ap.parse_args()
 digest=hashlib.sha256(args.model.read_bytes()).hexdigest();doc=App.openDocument(str(args.model));doc.recompute();sheet=doc.getObject('Parameters');parts=json.loads(args.manifest.read_text())['parts'];rows=[]
 for row in parts:
  ident=row['id']
  if not ident.startswith(('End_','RG_Buffer_','RG_Suspension_','HW_Wheelset_')):continue
  shape=doc.getObject(row['object_name']).Shape;surfaces=Counter(type(f.Surface).__name__ for f in shape.Faces);edge_curves=[];zero_pole_edges=0;curve_errors=[]
  for edge in shape.Edges:
   try:edge_curves.append(edge.Curve)
   except TypeError as exc:
    if edge.Length<1e-7:zero_pole_edges+=1
    else:curve_errors.append({'length_mm':edge.Length,'error':str(exc)})
  curves=Counter(type(c).__name__ for c in edge_curves);radii={}
  for face in shape.Faces:
   surface=face.Surface
   if hasattr(surface,'Radius'):radii.setdefault(type(surface).__name__,[]).append(float(surface.Radius))
  radii={k:sorted(set(round(x,9) for x in v)) for k,v in radii.items()};checks={'no_unreadable_nondegenerate_edges':not curve_errors}
  if ident.startswith('End_'):
   expected=float(sheet.EndCornerRadius);actual=[float(c.Radius) for c in edge_curves if type(c).__name__=='Circle'];checks['analytic_circular_corner_at_driving_radius']=any(abs(x-expected)<1e-6 for x in actual)
  elif ident.startswith('RG_Buffer_'):
   rise=float(sheet.BufferCapRise);half=float(sheet.BufferHeadDiameter)/2;expected=(half*half+rise*rise)/(2*rise);checks['analytic_spherical_cap_at_calculated_radius']=any(abs(x-expected)<1e-6 for x in radii.get('Sphere',[]))
  elif ident.startswith('RG_Suspension_'):checks['analytic_curved_leaf_cylinder_surfaces']=surfaces.get('Cylinder',0)>0
  elif ident.startswith('HW_Wheelset_'):checks['analytic_cylindrical_wheels_and_conical_pinpoints']=surfaces.get('Cylinder',0)>0 and surfaces.get('Cone',0)>0
  rows.append({'id':ident,'surface_types':dict(surfaces),'edge_curve_types':dict(curves),'surface_radii_mm':radii,'zero_length_analytic_pole_edges':zero_pole_edges,'unreadable_nondegenerate_edges':curve_errors,'checks':checks,'status':'PASS' if checks and all(checks.values()) else 'FAIL'})
 App.closeDocument(doc.Name);preserved=digest==hashlib.sha256(args.model.read_bytes()).hexdigest();record={'native_sha256':digest,'native_file':str(args.model),'runtime':App.Version(),'occ':Part.OCC_VERSION,'status':'PASS' if preserved and all(r['status']=='PASS' for r in rows) else 'FAIL','native_preserved':preserved,'parts':rows,'scope':'Underlying analytic BRep surfaces, not saved display tessellation. Circular spring-leaf curvature remains an explicitly inferred representation, not a recovered works profile. Mesh chordal targets and sampled actual surface distances are recorded separately.'};args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(rows),'curved native components',flush=True);return 0 if record['status']=='PASS' else 1

if __name__=='__main__':
 code=main();sys.stdout.flush();sys.stderr.flush();os._exit(code)
