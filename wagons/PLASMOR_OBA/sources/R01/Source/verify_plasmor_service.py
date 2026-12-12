#!/usr/bin/env python3
"""Independent sampled service paths for the actual Plasmor OBA native solids.

No builder or export module is imported. All contacts are tested from final
component solids, including bought hardware and brass-wire references. Listed
translations are discrete tests, not a continuous swept-volume certificate.
"""
import argparse,hashlib,json,os,sys,time,traceback
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod']
import FreeCAD as App, Part
ROOT=Path(__file__).resolve().parents[1]
TOL=1e-6

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bounds(s):
 b=s.optimalBoundingBox(False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def candidate(a,b):return all(min(a[k+3],b[k+3])-max(a[k],b[k])>1e-7 for k in range(3))
def write(path,data):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,indent=2)+'\n')

def trajectory(shapes,name,moving,direction,samples,omitted=(),role='required'):
 missing=sorted(set(moving)-set(shapes))
 if missing:return {'name':name,'status':'FAIL','missing':missing,'role':role}
 fixed={k:v for k,v in shapes.items() if k not in moving and k not in omitted};boxes={k:bounds(s) for k,s in fixed.items()}
 poses=[]
 for travel in samples:
  clashes=[];errors=[];exact=0
  for ident in moving:
   s=shapes[ident].copy();s.translate(App.Vector(*[travel*x for x in direction]));b=bounds(s)
   for target,t in fixed.items():
    if not candidate(b,boxes[target]):continue
    exact+=1
    try:
     common=s.common(t)
     if common.Volume>TOL:clashes.append({'moving':ident,'fixed':target,'volume_mm3':common.Volume,'intersection_bbox_mm':bounds(common)})
    except Exception as exc:errors.append({'moving':ident,'fixed':target,'error':repr(exc)})
  poses.append({'translation_mm':[travel*x for x in direction],'exact_pairs':exact,'clashes':clashes,'errors':errors,'status':'FAIL' if clashes or errors else 'PASS'})
 result={'name':name,'status':'PASS' if all(p['status']=='PASS' for p in poses) else 'FAIL','role':role,'moving_ids':list(moving),'omitted_ids':list(omitted),'direction':list(direction),'poses':poses,'scope':'Only the recorded translations were checked. Flexible fittings, screw engagement, hand/tool clearance, retention and physical removal are NOT RUN.'}
 failed=[c for p in poses for c in p['clashes']]
 print('PATH',name,result['status'],json.dumps(failed[:4]),flush=True)
 return result

def main(args):
 start=time.time();h0=sha(args.model);manifest=json.loads(args.manifest.read_text());doc=App.openDocument(str(args.model));doc.recompute()
 allshapes={r['id']:doc.getObject(r['object_name']).Shape.copy() for r in manifest['parts'] if not r.get('coupon')}
 shapes={r['id']:allshapes[r['id']] for r in manifest['parts'] if not any(r.get(k) for k in ('coupon','optional','option'))}
 inner=[i for i in shapes if i.startswith(('Post_Inner_','Wire_Lifting_Loop_'))]
 deck=[i for i in shapes if i=='Interior_Deck' or i.startswith(('Bolster_','Wire_Spanset_'))]
 extension=[i for i in shapes if i.startswith('Extension_')]
 endmodules=[i for i in shapes if i.startswith(('End_','Wire_End_Grab_','Lamp_Bracket_'))]
 report={'native_file':str(args.model),'native_sha256':h0,'manifest_sha256':sha(args.manifest),'runtime':App.Version(),'occ':Part.OCC_VERSION,'verifier_sha256':sha(__file__),'phase':args.phase,'method':'Independent native final-solid exact intersections at recorded sample positions. No builder imported. All native component/reference geometry participates unless the documented sequence first removes it.','assumptions':['Remove load banks before body service.','Remove relevant fasteners before moving their attached modules.','Withdraw each inner stanchion together with its lifting hoop.','Floor Spanset loops remain with the removable deck.','Carrier/bearing/wheelset modules lower together after access is gained through the deck.','Support the wagon clear of the track for downward wheelset and coupling removal.','End modules, if the checked sequence requires them removed, must use reversible retention; permanent gluing invalidates that sequence.'],'trajectories':[],'diagnostics':[],'continuous_sweep':'NOT RUN','physical_assembly_and_access':'NOT RUN','screwdriver_and_finger_clearance':'NOT RUN'}
 def check(name,moving,direction,samples,omit=(),scene=None,diagnostic=False):
  r=trajectory(scene or shapes,name,moving,direction,samples,omit,'diagnostic' if diagnostic else 'required')
  report['diagnostics' if diagnostic else 'trajectories'].append(r);write(args.report,report);return r
 phases={'loads','extensions','deck','running','yaw'} if args.phase=='all' else {args.phase}
 if 'loads' in phases:
  for prefix,title in [('Load_Bank_','High exhibition interpretation'),('Load_Low_Bank_','Representative low option')]:
   banks=[prefix+'A',prefix+'B'];scene=dict(shapes);scene.update({i:allshapes[i] for i in banks})
   for bank in banks:check(title+': withdraw '+bank,[bank],[0,0,1],[0,.1,.3,.6,1,2,5,10,20,30,45],scene=scene)
   check(title+': withdraw both banks',banks,[0,0,1],[0,.1,.3,.6,1,2,5,10,20,30,45],scene=scene)
 if 'extensions' in phases:
  for ident in extension:check('Withdraw conversion '+ident,[ident],[0,0,1],[0,.1,.25,.5,1,1.5,2,3,4,8,15,25])
 if 'deck' in phases:
  check('Rejected: deck with floor fittings before removing inner posts',deck,[0,0,1],[12],diagnostic=True)
  for side in ('L','R'):
   for i in (1,2,3):
    ids=['Post_Inner_'+side+str(i),'Wire_Lifting_Loop_'+side+str(i)]
    check('Withdraw inner post and hoop '+side+str(i),ids,[0,0,1],[.1,.5,1,2,4,8,12,20])
  direct=check('Deck with floor loops/bolsters, inner posts removed, ends fitted',deck,[0,0,1],[.1,.25,.5,1,2,4,8,12,14,16,18,25,40],inner,diagnostic=True)
  if direct['status']=='PASS':
   direct['role']='required';report['diagnostics'].remove(direct);report['trajectories'].append(direct)
   report['accepted_deck_sequence']='Load banks off; inner posts and hoops off; remove deck with bolsters and floor loops. Ends and extensions may remain.'
  else:
   # Keep the genuine blocked path. Test a practical reversible end-removal
   # alternative explicitly; never erase the original obstruction evidence.
   for ident in extension:check('Before deck: withdraw '+ident,[ident],[0,0,1],[.1,.5,1,2,4,8,15,25],inner)
   for end in ('A','B'):
    ids=['End_'+end,'Wire_End_Grab_'+end+'L','Wire_End_Grab_'+end+'R','Lamp_Bracket_'+end]
    check('Before deck: withdraw original end module '+end,ids,[0,0,1],[.1,.25,.5,1,2,3,4,8,12,20,35],inner+extension)
   check('Deck after removing inner posts and both complete end modules',deck,[0,0,1],[.1,.25,.5,1,2,4,8,12,18,25,40],inner+extension+endmodules)
   report['accepted_deck_sequence']='Proposed conditional sequence: load banks off; inner posts/hoops off; extensions off; both original end modules with attached grabs/lamp brackets off; lift deck with bolsters/floor loops. Valid only if every required path passes and ends use reversible retention.'
  for i in range(1,7):check('Lift stowed bolster '+str(i),['Bolster_'+str(i)],[0,0,1],[.05,.1,.2,.4,.8,1.5,3])
 if 'running' in phases:
  omitted=deck+inner+extension+endmodules
  for axle in ('A','B'):
   ids=['HW_Wheelset_'+axle]+[prefix+axle+side for prefix in ('RG_Carrier_','HW_Bearing_') for side in ('L','R')]
   check('Lower wheelset, bearings and carriers '+axle,ids,[0,0,-1],[0,.1,.25,.5,1,2,4,8,16],omitted)
  for end in ('A','B'):
   check('Remove NEM cassette downward after pivot screw removal '+end,['RG_NEM_'+end],[0,0,-1],[.05,.1,.25,.5,1,2,4,8,16])
 if 'yaw' in phases:
  parameters=doc.Parameters
  for end,sign in [('A',-1),('B',1)]:
   ident='RG_NEM_'+end;x=sign*(float(parameters.FrameLength)/2-float(parameters.NEMPivotSetback));fixed={k:v for k,v in shapes.items() if k!=ident};boxes={k:bounds(v) for k,v in fixed.items()};poses=[]
   for angle in range(-10,11):
    s=shapes[ident].copy();s.rotate(App.Vector(x,0,0),App.Vector(0,0,1),angle);b=bounds(s);clashes=[]
    for target,t in fixed.items():
     if candidate(b,boxes[target]):
      c=s.common(t)
      if c.Volume>TOL:clashes.append({'moving':ident,'fixed':target,'volume_mm3':c.Volume,'intersection_bbox_mm':bounds(c)})
    poses.append({'angle_degrees':angle,'clashes':clashes,'status':'FAIL' if clashes else 'PASS'})
   report['trajectories'].append({'name':'Cassette yaw '+end,'status':'PASS' if all(p['status']=='PASS' for p in poses) else 'FAIL','pivot_x_mm':x,'poses':poses,'scope':'Cassette only; no accepted bought-head geometry or physical centring test.'})
 App.closeDocument(doc.Name);report['native_preserved']=sha(args.model)==h0;report['seconds']=time.time()-start
 report['status']='PASS' if report['native_preserved'] and all(t['status']=='PASS' for t in report['trajectories']) else 'FAIL'
 write(args.report,report);print('SERVICE_RESULT',report['status'],report['phase'],report['seconds'],flush=True);return 0 if report['status']=='PASS' else 1

if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--model',type=Path,default=ROOT/'BR_Plasmor_OBA_R01.FCStd');ap.add_argument('--manifest',type=Path,default=ROOT/'records/build_manifest.json');ap.add_argument('--report',type=Path,default=ROOT/'records/independent_service.json');ap.add_argument('--phase',choices=['all','loads','extensions','deck','running','yaw'],default='all');args=ap.parse_args()
 try:code=main(args)
 except Exception as exc:
  failure={'status':'FAIL','error':repr(exc),'traceback':traceback.format_exc()};write(args.report,failure);print(json.dumps(failure),flush=True);code=1
 sys.stdout.flush();sys.stderr.flush();os._exit(code)
