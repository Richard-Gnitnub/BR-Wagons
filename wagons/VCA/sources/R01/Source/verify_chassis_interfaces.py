"""Compare native VCA components and retained interfaces with VBB R02.

Run with FreeCAD's Python environment:
  /usr/bin/python3 source/verify_chassis_interfaces.py --candidate VCA_R01.FCStd \
      --donor /path/to/VBB_R02.FCStd --output records/chassis_interfaces.json

This is a read-only local-solid/interface comparison. The separate final native
validator owns wheel and screw envelopes, installation paths and collision checks.
No physical fit, printer performance or running result is implied.
"""
import sys,os,json,argparse,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App,Part

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def bounds(shape):
 b=shape.optimalBoundingBox()
 return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--candidate',required=True);ap.add_argument('--donor',required=True);ap.add_argument('--output',required=True)
 args=ap.parse_args()
 cp=Path(args.candidate).resolve();dp=Path(args.donor).resolve();op=Path(args.output).resolve()
 before={str(cp):digest(cp),str(dp):digest(dp)}
 d=App.openDocument(str(cp));d.recompute();old=App.openDocument(str(dp));old.recompute()
 r={'scope':'Read-only saved native geometry comparison and retained parameter values; physical hardware unmeasured.',
    'candidate':str(cp),'donor':str(dp),'input_sha256':before,'retained_geometry':[],'retained_parameters':[],
    'physical_fit':'NOT RUN','final_envelopes_and_installation':'See separate final native verification record.'}
 names=['BearingBlock'+t for t in ('AL','AR','BL','BR')]+['HydraulicBuffer'+t for t in ('AL','AR','BL','BR')]+['BearingTrialCoupon']
 for name in names:
  a=d.getObject(name).Shape;b=old.getObject(name).Shape
  bd=max(abs(x-y) for x,y in zip(bounds(a),bounds(b)));vd=abs(a.Volume-b.Volume)
  sd=a.cut(b).Volume+b.cut(a).Volume
  r['retained_geometry'].append({'object':name,'maximum_bound_difference_mm':bd,'volume_difference_mm3':vd,
      'symmetric_difference_mm3':sd,'status':'PASS' if bd<1e-6 and vd<1e-5 and sd<1e-5 else 'FAIL'})
 for alias in ('AxleLength','AxleDiameter','BearingDiameter','BearingDepth','BearingFlangeDia','BearingFlangeDepth',
               'BearingMouthSpacing','BearingBackWall','BearingMountPilot','BearingMountClearance','BearingMountOffset',
               'BodyMountX','BodyMountY','BodyMountClearance','BodyMountHeadDiameter','BodyMountBossHeight','BodyMountNutAF',
               'BufferProjection','BufferHeadDia','BufferSpacing','BufferHeight'):
  a=d.Parameters.get(alias).Value;b=old.Parameters.get(alias).Value
  r['retained_parameters'].append({'parameter':alias,'vca_mm':a,'vbb_mm':b,'status':'PASS' if abs(a-b)<1e-8 else 'FAIL'})
 after={str(cp):digest(cp),str(dp):digest(dp)};r['inputs_unchanged']=before==after
 r['status']='PASS' if r['inputs_unchanged'] and all(x['status']=='PASS' for key in ('retained_geometry','retained_parameters') for x in r[key]) else 'FAIL'
 op.parent.mkdir(parents=True,exist_ok=True);op.write_text(json.dumps(r,indent=2))
 print(json.dumps({'status':r['status'],'geometry_checks':len(r['retained_geometry']),'parameter_checks':len(r['retained_parameters']),'inputs_unchanged':r['inputs_unchanged']}),flush=True)
 App.closeDocument(d.Name);App.closeDocument(old.Name)
 sys.stdout.flush();os._exit(0 if r['status']=='PASS' else 1)

if __name__=='__main__':main()
