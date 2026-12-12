"""Compare final VBA component geometry with preserved VBB R02 native donor.

Run with stock FreeCAD Python, passing --donor when the preserved donor is not
in the sibling research tree. This audit reads both native files and never saves
them; it is separate from building or editing the self-contained VBA document.
"""
import argparse,hashlib,json,os,sys,time
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1]

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bounds(shape):
 b=shape.optimalBoundingBox(False,False)
 return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def value(p,key):
 q=getattr(p,key);return float(q.Value if hasattr(q,'Value') else q)
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--master',type=Path,default=ROOT/'VBA_R01.FCStd')
 ap.add_argument('--donor',type=Path,default=ROOT.parent/'donors/VBB_R02_Pack/VBB_R02/VBB_R02.FCStd')
 ap.add_argument('--report',type=Path,default=ROOT/'records/component_reuse_geometry.json')
 args=ap.parse_args();started=time.time()
 before={str(p.resolve()):digest(p) for p in [args.master,args.donor]}
 candidate=App.openDocument(str(args.master.resolve()));donor=App.openDocument(str(args.donor.resolve()))
 cm={o.PartID:o for o in candidate.Objects if 'PartID' in o.PropertiesList}
 dm={o.PartID:o for o in donor.Objects if 'PartID' in o.PropertiesList}
 ids=['Bearing_Block_'+t for t in ('AL','AR','BL','BR')]+['Hydraulic_Buffer_'+t for t in ('AL','AR','BL','BR')]+['Bearing_Fit_Coupon']
 checks=[]
 for ident in ids:
  a=cm[ident].Shape;b=dm[ident].Shape
  bound_delta=max(abs(x-y) for x,y in zip(bounds(a),bounds(b)))
  volume_delta=a.Volume-b.Volume
  symmetric=a.cut(b).Volume+b.cut(a).Volume
  rec={'id':ident,'candidate_object':cm[ident].Name,'donor_object':dm[ident].Name,
       'maximum_bound_difference_mm':bound_delta,'volume_difference_mm3':volume_delta,
       'symmetric_difference_mm3':symmetric,'status':'PASS' if bound_delta<1e-7 and abs(volume_delta)<1e-7 and symmetric<1e-7 else 'FAIL'}
  checks.append(rec);print(ident,rec['status'],flush=True)
 params=[]
 for key in ['FrameLength','Wheelbase','FloorHeight','FloorThickness','BodyWidth','WheelDiameter',
   'AxleLength','AxleDiameter','BearingDiameter','BearingDepth','BearingFlangeDia','BearingFlangeDepth','BearingMouthSpacing',
   'BearingBackWall','BearingMountPilot','BearingMountClearance','BearingMountOffset',
   'BodyMountX','BodyMountY','BodyMountClearance','BodyMountHeadDiameter','BodyMountBossHeight','BodyMountNutAF',
   'BufferProjection','BufferHeadDia','BufferSpacing','BufferHeight']:
  c=value(candidate.Parameters,key);d=value(donor.Parameters,key)
  params.append({'parameter':key,'vba_mm':c,'vbb_mm':d,'status':'PASS' if abs(c-d)<1e-9 else 'FAIL'})
 App.closeDocument(candidate.Name);App.closeDocument(donor.Name)
 after={str(p.resolve()):digest(p) for p in [args.master,args.donor]}
 result={'schema':'VBA-final-donor-geometry-comparison-1','scope':'Final saved native geometry comparison against preserved VBB R02; no builder imports, recompute or saving; physical fits not tested.',
  'master':str(args.master.resolve()),'donor':str(args.donor.resolve()),'input_hashes_before':before,'input_hashes_after':after,
  'inputs_unchanged':before==after,'retained_geometry':checks,'retained_parameters':params,
  'physical_hardware':'NOT RUN: bearings, wheelsets, screws and couplings remain nominal/unmeasured.',
  'status':'PASS' if before==after and all(c['status']=='PASS' for c in checks+params) else 'FAIL',
  'runtime':App.Version(),'occ':Part.OCC_VERSION,'seconds':time.time()-started,
  'verifier_sha256':digest(Path(__file__))}
 args.report.write_text(json.dumps(result,indent=2));print(result['status'],result['seconds'],flush=True)
 return 0 if result['status']=='PASS' else 1
if __name__=='__main__':
 rc=main();sys.stdout.flush();sys.stderr.flush();os._exit(rc)
