#!/usr/bin/env python3
"""Bounded independent JointClearance edit/persistence test.
Uses actual mating line probes and a full final-part geometric inventory on
saved reopen. It does not use potentially expensive coincident-solid Boolean
symmetric differences; their separately recorded execution is not promoted.
"""
import argparse,hashlib,json,os,shutil,sys,time,traceback
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod']
import FreeCAD as App,Part
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bounds(s):
 b=s.optimalBoundingBox(False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def errors(d):return [{'object':o.Name,'state':list(o.State),'status':o.getStatusString()} for o in d.Objects if 'Error' in o.State or 'Invalid' in o.State]
def q(d,k):return float(getattr(d.Parameters,k))
def cell(p,k):return next(c for c in p.getNonEmptyCells() if p.getAlias(c)==k)
def shape(d,r):return d.getObject(r['object_name']).Shape

def inventory(d,rows):
 result={}
 for r in rows:
  s=shape(d,r);verts=sorted([[round(v.Point.x,7),round(v.Point.y,7),round(v.Point.z,7)] for v in s.Vertexes]);faces=[]
  for face in s.Faces:
   c=face.CenterOfMass;faces.append([type(face.Surface).__name__,round(face.Area,7),round(c.x,7),round(c.y,7),round(c.z,7)]+[round(x,7) for x in bounds(face)])
  faces.sort(key=lambda r:(r[0],round(r[2],5),round(r[3],5),round(r[4],5),round(r[1],5),tuple(round(v,5) for v in r[5:])))
  result[r['id']]={'valid':s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,'area_mm2':s.Area,'bbox_mm':bounds(s),'topology_counts':[len(s.Vertexes),len(s.Edges),len(s.Faces)],'vertices':verts,'faces':faces}
 return result

def compare(a,b):
 checks=[]
 for ident,x in a.items():
  y=b[ident];bd=max(abs(i-j) for i,j in zip(x['bbox_mm'],y['bbox_mm']));vd=abs(x['volume_mm3']-y['volume_mm3']);ad=abs(x['area_mm2']-y['area_mm2']);topology=x['topology_counts']==y['topology_counts']
  vertices=len(x['vertices'])==len(y['vertices']) and max([abs(i-j) for p,q in zip(x['vertices'],y['vertices']) for i,j in zip(p,q)]+[0])<2e-6
  faces=len(x['faces'])==len(y['faces']) and all(p[0]==q[0] and max(abs(i-j) for i,j in zip(p[1:],q[1:]))<2e-5 for p,q in zip(x['faces'],y['faces']))
  okay=max(bd,vd,ad)<1e-5 and topology and vertices and faces and y['valid'] and y['solids']==1
  checks.append({'id':ident,'bounds_delta_mm':bd,'volume_delta_mm3':vd,'area_delta_mm2':ad,'topology_counts_equal':topology,'all_sorted_vertices_agree':vertices,'all_sorted_surface_type_area_centroid_bounds_agree':faces,'status':'PASS' if okay else 'FAIL'})
 return checks

def interval(s,axis,point,span,void=False):
 a=list(point);b=list(point);a[axis]-=span;b[axis]+=span;ln=Part.makeLine(App.Vector(*a),App.Vector(*b));sh=ln.cut(s) if void else s.common(ln);hits=[]
 for e in sh.Edges:
  bb=bounds(e);lo=bb[axis];hi=bb[axis+3]
  if lo-1e-7<=point[axis]<=hi+1e-7:hits.append([lo,hi])
 if len(hits)!=1:raise ValueError('Expected one probe interval: '+repr(hits))
 return hits[0]
def dimensions(d,rows):
 byid={r['id']:r for r in rows};floor=shape(d,byid['Interior_Deck']);b=bounds(floor)
 pp=[-2.5*q(d,'BolsterPitch'),0,q(d,'DeckHeight')-q(d,'BolsterThickness')/2]
 slot=interval(floor,0,pp,3,True)
 return {'floor_length':b[3]-b[0],'bolster_recess_width':slot[1]-slot[0],'frame_volume':shape(d,byid['Primary_Chassis']).Volume,'floor_volume':floor.Volume}

def main(a):
 start=time.time();h=sha(a.model);rows=json.loads(a.manifest.read_text())['parts'];a.work.mkdir(parents=True,exist_ok=True);working=a.work/'JointClearance_bounded_working.FCStd';shutil.copy2(a.model,working)
 d=App.openDocument(str(working));d.recompute();p=d.Parameters;c=cell(p,'JointClearance');old=p.getContents(c);v=q(d,'JointClearance');before=inventory(d,rows);dim0=dimensions(d,rows);checks=[]
 delta=.03;p.set(c,str(v+delta)+' mm');d.recompute();edited=inventory(d,rows);dim1=dimensions(d,rows);editerrors=errors(d)
 checks.append({'name':'actual floor length change','measured_mm':dim1['floor_length']-dim0['floor_length'],'expected_mm':-2*delta,'status':'PASS' if abs(dim1['floor_length']-dim0['floor_length']+2*delta)<1e-5 else 'FAIL'})
 checks.append({'name':'actual bolster recess width change','measured_mm':dim1['bolster_recess_width']-dim0['bolster_recess_width'],'expected_mm':2*delta,'status':'PASS' if abs(dim1['bolster_recess_width']-dim0['bolster_recess_width']-2*delta)<1e-5 else 'FAIL'})
 checks.append({'name':'actual body joints alter both frame and floor material','frame_volume_delta_mm3':dim1['frame_volume']-dim0['frame_volume'],'floor_volume_delta_mm3':dim1['floor_volume']-dim0['floor_volume'],'status':'PASS' if abs(dim1['frame_volume']-dim0['frame_volume'])>1e-6 and abs(dim1['floor_volume']-dim0['floor_volume'])>1e-6 else 'FAIL'})
 ep=a.work/'JointClearance_bounded_edited.FCStd';d.saveAs(str(ep));App.closeDocument(d.Name);d=App.openDocument(str(ep));d.recompute();edited_reopen=compare(edited,inventory(d,rows));editedvalue=q(d,'JointClearance');reopenerrors=errors(d)
 d.Parameters.set(cell(d.Parameters,'JointClearance'),old);d.recompute();restoreerrors=errors(d);restored=compare(before,inventory(d,rows));rp=a.work/'JointClearance_bounded_restored.FCStd';d.saveAs(str(rp));App.closeDocument(d.Name);d=App.openDocument(str(rp));d.recompute();restored_reopen=compare(before,inventory(d,rows));restorevalue=q(d,'JointClearance');finalerrors=errors(d);App.closeDocument(d.Name)
 changed=[{'id':ident,'volume_delta_mm3':edited[ident]['volume_mm3']-before[ident]['volume_mm3'],'bbox_delta_max_mm':max(abs(i-j) for i,j in zip(before[ident]['bbox_mm'],edited[ident]['bbox_mm']))} for ident in before if abs(edited[ident]['volume_mm3']-before[ident]['volume_mm3'])>1e-6 or max(abs(i-j) for i,j in zip(before[ident]['bbox_mm'],edited[ident]['bbox_mm']))>1e-5]
 trial={'parameter':'JointClearance','from':v,'to':v+delta,'increment':delta,'checks':checks,'changed_components':changed,'edit_errors':editerrors,'edited_reopen_errors':reopenerrors,'restore_errors':restoreerrors,'restored_reopen_errors':finalerrors,'edited_reopen_value':editedvalue,'restored_reopen_value':restorevalue,'edited_reopen_geometry':edited_reopen,'restoration':restored,'restored_reopen_geometry':restored_reopen,'comparison_method':'Placed bounds, volume, area, topology counts, every vertex coordinate and each face surface type/area/centroid/bounds, independently after actual saved reopen. Coincident-solid Boolean difference is not used by this bounded method.','exact_boolean_symmetric_difference':'NOT RUN by this alternate method'}
 trial['status']='PASS' if not any([editerrors,reopenerrors,restoreerrors,finalerrors]) and all(r['status']=='PASS' for r in checks+edited_reopen+restored+restored_reopen) and abs(editedvalue-v-delta)<1e-8 and abs(restorevalue-v)<1e-8 and sha(a.model)==h else 'FAIL'
 result={'status':trial['status'],'input_file':str(a.model),'native_sha256':h,'runtime':App.Version(),'tests':[trial],'source_preserved':sha(a.model)==h,'method':'Independent targeted actual-interface probes and complete final-part geometric inventory, with edit/restoration save-close-reopen. No builder imported. Resource-limited exact Boolean attempts remain separately recorded and are not claimed complete.','seconds':time.time()-start,'validator_sha256':sha(Path(__file__))};a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,indent=2)+'\n');print('JOINT_CLEARANCE_BOUNDED',trial['status'],len(changed),result['seconds'],flush=True);return 0 if trial['status']=='PASS' else 1
if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--model',type=Path,default=ROOT/'BR_Plasmor_OBA_R01.FCStd');ap.add_argument('--manifest',type=Path,default=ROOT/'records/build_manifest.json');ap.add_argument('--work',type=Path,default=ROOT.parent/'work/joint_clearance_bounded');ap.add_argument('--report',type=Path,default=ROOT/'records/independent_edit_JointClearance_final.json');a=ap.parse_args()
 try:code=main(a)
 except Exception as exc:
  result={'status':'FAIL','error':repr(exc),'traceback':traceback.format_exc()};a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True);code=1
 sys.stdout.flush();sys.stderr.flush();os._exit(code)
