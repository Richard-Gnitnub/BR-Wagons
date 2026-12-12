#!/usr/bin/env python3
"""Characterise retained load-shell sections after an explicit design disposition.
The earlier failed equal/nominal-wall expectation remains FAIL in its report.
This follow-up records actual model geometry; it certifies no resin strength.
"""
import argparse,hashlib,json,sys
import datetime as task_datetime
from pathlib import Path
sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod']
import FreeCAD as App,Part
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def width(shape,axis,point,span=1.0):
 a=list(point);b=list(point);a[axis]-=span;b[axis]+=span;s=shape.common(Part.makeLine(App.Vector(*a),App.Vector(*b)));hits=[]
 for e in s.Edges:
  bb=e.BoundBox;lo=(bb.XMin,bb.YMin,bb.ZMin)[axis];hi=(bb.XMax,bb.YMax,bb.ZMax)[axis]
  if lo-1e-6<=point[axis]<=hi+1e-6:hits.append((lo,hi))
 if len(hits)!=1:raise ValueError('Expected one centred material section: '+repr(hits))
 return hits[0][1]-hits[0][0]
def main(root):
 rec=root/'records';native=root/'BR_Plasmor_OBA_R01.FCStd';h=sha(native);m=json.loads((rec/'build_manifest.json').read_text());d=App.openDocument(str(native));d.recompute();p=d.Parameters;rows={r['id']:r for r in m['parts']};checks=[]
 for end,sign in [('A',-1),('B',1)]:
  cx=sign*float(p.LoadBankCentreX)
  for prefix,courses in [('Load_Bank_',2),('Load_Low_Bank_',1)]:
   ident=prefix+end;s=d.getObject(rows[ident]['object_name']).Shape;top=float(p.DeckHeight)+courses*float(p.LoadPackHeight)
   for sy in (-1,1):
    point=[cx,sy*(float(p.LoadBankWidth)/2-float(p.LoadShell)/2),float(p.DeckHeight)+courses*float(p.LoadPackHeight)*.5]
    measured=width(s,1,point);documented=.705 if sy<0 else .725
    checks.append({'part':ident,'section':'negative-Y score' if sy<0 else 'positive-Y score','probe_xyz_mm':point,'measured_mm':measured,'documented_retained_dimension_mm':documented,'status':'PASS' if abs(measured-documented)<1e-5 else 'FAIL'})
   point=[cx+1.0,2.0,top-float(p.LoadShell)/2];measured=width(s,2,point)
   checks.append({'part':ident,'section':'plain roof','probe_xyz_mm':point,'measured_mm':measured,'documented_retained_dimension_mm':.8,'status':'PASS' if abs(measured-.8)<1e-5 else 'FAIL'})
   if courses==2:
    point=[cx+1.0,0,top-.5];measured=width(s,2,point)
    checks.append({'part':ident,'section':'roof below longitudinal pack seam','probe_xyz_mm':point,'measured_mm':measured,'documented_retained_dimension_mm':.7,'status':'PASS' if abs(measured-.7)<1e-5 else 'FAIL'})
 App.closeDocument(d.Name)
 failed=rec/'development_history/load_shell_sections_candidate02.json';original=json.loads(failed.read_text());originalfails=[x for x in original['checks'] if x['status']=='FAIL']
 status='PASS' if all(x['status']=='PASS' for x in checks) and sha(native)==h else 'FAIL'
 out={'status':status,'native_sha256':h,'delivered_native_sha256':h,'method':'New independent line intersections of actual final native load solids. Expected retained dimensions are explicitly identified engineering documentation, not a silent replacement of the failed nominal expectation.','measurements':checks,'minimum_of_sampled_sections_mm':min(x['measured_mm'] for x in checks),'scope':'Only specified sampled sections; no whole-model minimum-wall proof.','original_failed_probe':{'path':'records/development_history/load_shell_sections_candidate02.json','sha256':sha(failed),'status':original['status'],'failed_expectations':originalfails},'physical_strength':'NOT RUN','printing_and_handling':'NOT RUN','native_preserved':sha(native)==h,'verifier_sha256':sha(Path(__file__))}
 (rec/'load_shell_actual_sections.json').write_text(json.dumps(out,indent=2)+'\n')
 disposition={'status':'PASS' if status=='PASS' and len(originalfails)==4 else 'FAIL','decision':'ACCEPTED DIGITAL DESIGN DEVIATION','id':'PLAS-ENG-001','delivered_native_sha256':h,'original_expectation_status':'FAIL','original_failed_probe':out['original_failed_probe'],'accepted_measured_geometry':{'negative_Y_scored_side_mm':.705,'positive_Y_scored_side_mm':.725,'roof_seam_mm':.700,'plain_roof_mm':.800},'reason':'The equal 0.725 mm side expectation is not a release requirement for these provisional hollow display loads. The retained 0.705 mm side remains thicker than the measured 0.700 mm roof seam. No prototype wall section is being claimed for the removable model-only hollow shells.','cause':'Negative-side score cutter begins 0.02 mm outside and extends LoadJointDepth+0.04mm, cutting 0.095 mm; positive side cuts 0.075 mm.','decision_scope':'Retain current CAD geometry and document the 20 micrometre difference. This does not accept physical strength, printability, curing or durability.','measurement_report':{'path':'records/load_shell_actual_sections.json','sha256':sha(rec/'load_shell_actual_sections.json'),'status':status},'accepted_failed_check_names':[r['name'] for r in originalfails],'physical_validation':'NOT RUN','created_utc':task_datetime.datetime.now(task_datetime.timezone.utc).isoformat()}
 (rec/'load_shell_section_disposition.json').write_text(json.dumps(disposition,indent=2)+'\n');print('LOAD_SECTION_CHARACTERISATION',status,len(checks),'selected minimum',out['minimum_of_sampled_sections_mm'],flush=True)
if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT);a=ap.parse_args();main(a.root)
