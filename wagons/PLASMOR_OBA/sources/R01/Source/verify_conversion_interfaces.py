#!/usr/bin/env python3
"""Independent actual-solid line probes of Plasmor conversion interfaces.
Manufacturing dimensions are tested as model geometry, not prototype evidence.
"""
import argparse,hashlib,json,os,sys,time,traceback
from pathlib import Path
sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod']
import FreeCAD as App,Part
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def val(p,k):return float(getattr(p,k))
def intervals(s,axis,point,span,void=False):
 a=list(point);b=list(point);a[axis]-=span;b[axis]+=span;line=Part.makeLine(App.Vector(*a),App.Vector(*b));cut=line.cut(s) if void else s.common(line);result=[]
 for edge in cut.Edges:
  b=edge.BoundBox;lo=(b.XMin,b.YMin,b.ZMin)[axis];hi=(b.XMax,b.YMax,b.ZMax)[axis]
  if hi-lo>1e-8:result.append([lo,hi])
 return sorted(result)
def at_point(s,axis,point,span,void=False):
 found=[r for r in intervals(s,axis,point,span,void) if r[0]-1e-6<=point[axis]<=r[1]+1e-6]
 if len(found)!=1:raise ValueError('Expected one section around probe point; got '+repr(found))
 return found[0]
def main(a):
 start=time.time();h=sha(a.model);m=json.loads(a.manifest.read_text());d=App.openDocument(str(a.model));d.recompute();p=d.Parameters;parts={r['id']:d.getObject(r['object_name']).Shape for r in m['parts']};checks=[]
 def test(name,actual,expected,context=None):
  r={'name':name,'measured_mm':actual,'expected_mm':expected,'status':'PASS' if abs(actual-expected)<1e-5 else 'FAIL'}
  if context:r.update(context)
  checks.append(r)
 def width(s,axis,point,span,void=False):
  r=at_point(s,axis,point,span,void);return r[1]-r[0]
 endz=val(p,'OverallHeight');pos=val(p,'EndPosition');dy=val(p,'EndTabY');top=val(p,'ExtendedEndHeight');deckz=val(p,'DeckHeight')
 for end,sign in [('A',-1),('B',1)]:
  original=parts['End_'+end];extension=parts['Extension_'+end]
  test(end+' extension plain plate thickness',width(extension,0,[sign*(pos-.375),0,(endz+top)/2],2),val(p,'ExtensionThickness'),{'convention':'material thickness'})
  centre_x=sign*(pos-.90)
  for side in (-1,1):
   y=side*dy;z=endz-.75
   bore=width(original,1,[centre_x,y,z],.90,True);peg=width(extension,1,[centre_x,y,z],.8)
   test(end+str(side)+' extension socket diameter',bore,val(p,'ExtensionSpigotDiameter')+2*val(p,'ExtensionJointClearance'),{'convention':'DIAMETER'})
   test(end+str(side)+' extension peg diameter',peg,val(p,'ExtensionSpigotDiameter'),{'convention':'DIAMETER'})
   test(end+str(side)+' extension actual radial clearance',(bore-peg)/2,val(p,'ExtensionJointClearance'),{'convention':'RADIAL; half socket-minus-peg diameter'})
   female=at_point(original,2,[centre_x,y,endz-1.0],1.4,True);male=at_point(extension,2,[centre_x,y,endz-1.0],1.4)
   test(end+str(side)+' extension socket bottom clearance',male[0]-female[0],val(p,'ExtensionSocketExtraDepth'),{'convention':'TOTAL axial gap'})
  base=at_point(original,2,[sign*(pos-.4),0,endz-.1],.3)
  upper=at_point(extension,2,[sign*(pos-.4),0,endz+.2],.3)
  test(end+' plain panel joint gap',upper[0]-base[1],val(p,'ExtensionJointGap'),{'convention':'TOTAL vertical gap; measured away from overlapping ribs'})
  for side in (-1,1):
   y=side*val(p,'ExtensionInnerRibY')
   test(end+str(side)+' upper channel web width',width(extension,1,[sign*(pos+.5),y,endz+1.0],.7),.32,{'convention':'material section; fixed model parameter in current source'})
   test(end+str(side)+' upper channel cap thickness',width(extension,0,[sign*(pos+val(p,'ExtensionRibDepth')-.125),y+.50,endz+1.0],.4),.25,{'convention':'material section; fixed model parameter in current source'})
  test(end+' top cap projecting lip thickness',width(extension,2,[sign*(pos+.125),0,top-.125],.4),.25,{'convention':'material section; lip away from underlying plate'})
 floor=parts['Interior_Deck']
 for end,sign in [('A',-1),('B',1)]:
  load=parts['Load_Bank_'+end]
  for sx in (-1,1):
   for sy in (-1,1):
    x=sign*val(p,'LoadBankCentreX')+sx*val(p,'LoadFootX');y=sy*val(p,'LoadFootY');z=deckz-.30;label=end+str(sx)+str(sy)
    bore=width(floor,0,[x,y,z],1.0,True);pin=width(load,0,[x,y,z],1.0)
    test(label+' load locator bore diameter',bore,val(p,'LoadPinDiameter')+2*val(p,'LoadLocationClearance'),{'convention':'DIAMETER'})
    test(label+' load locator pin diameter',pin,val(p,'LoadPinDiameter'),{'convention':'DIAMETER'})
    test(label+' load locator radial clearance',(bore-pin)/2,val(p,'LoadLocationClearance'),{'convention':'RADIAL'})
    female=at_point(floor,2,[x,y,deckz-.3],1.0,True);male=at_point(load,2,[x,y,deckz-.3],1.0)
    test(label+' load locator bottom gap',male[0]-female[0],.10,{'convention':'TOTAL axial gap; source fixed0.10mm'})
 for side,sy in [('L',-1),('R',1)]:
  for k in range(1,5):
   ident='Wire_Spanset_'+side+str(k);wire=parts[ident];cx=(k-2.5)*val(p,'DoorPitch');y=sy*val(p,'AnchorLoopY');z=deckz-.20
   for sx in (-1,1):
    x=cx+sx*val(p,'AnchorLoopSpacing')/2
    bore=width(floor,1,[x,y,z],.35,True);rod=width(wire,1,[x,y,z],.35)
    test(ident+str(sx)+' actual floor-wire bore allowance',bore-rod,.10,{'convention':'DIAMETRAL; measured bore minus actual wire envelope'})
 # Selected critical load-shell sections: side scores and upper seam are
 # independently measured; they do not imply a global minimum-wall proof.
 for end,sign in [('A',-1),('B',1)]:
  cx=sign*val(p,'LoadBankCentreX')
  for prefix,courses in [('Load_Bank_',2),('Load_Low_Bank_',1)]:
   ident=prefix+end;load=parts[ident];ztop=deckz+courses*val(p,'LoadPackHeight')
   for sy in (-1,1):
    yy=sy*(val(p,'LoadBankWidth')/2-val(p,'LoadShell')/2)
    test(ident+str(sy)+' wall at a vertical surface score',width(load,1,[cx,yy,deckz+courses*val(p,'LoadPackHeight')*.5],1.0),val(p,'LoadShell')-val(p,'LoadJointDepth'),{'convention':'selected material thickness'})
   test(ident+' roof away from scores',width(load,2,[cx+1.0,2.0,ztop-val(p,'LoadShell')/2],1.0),val(p,'LoadShell'),{'convention':'selected material thickness'})
   if courses==2:
    test(ident+' roof under longitudinal pack seam',width(load,2,[cx+1.0,0,ztop-.50],1.0),val(p,'LoadShell')-.10,{'convention':'selected material thickness; top groove depth0.10mm'})
 loaded_distances=[]
 for ident in ('Load_Bank_A','Load_Bank_B','Load_Low_Bank_A','Load_Low_Bank_B'):
  row={'load':ident,'loop_clearances_mm':{wire:parts[ident].distToShape(s)[0] for wire,s in parts.items() if wire.startswith('Wire_Spanset_')}}
  row['minimum_loop_gap_mm']=min(row['loop_clearances_mm'].values());row['status']='PASS' if row['minimum_loop_gap_mm']>1e-5 else 'FAIL';loaded_distances.append(row)
 App.closeDocument(d.Name)
 result={'status':'PASS' if all(r['status']=='PASS' for r in checks+loaded_distances) and sha(a.model)==h else 'FAIL','native_file':str(a.model),'native_sha256':h,'method':'Independent intersections of straight line probes with final solids or their voids; paired peg/bore differences measure actual clearances. Reference loops tested against complete actual load solids by exact minimum distance. No authoring code imported.','checks':checks,'load_loop_clearance':loaded_distances,'source_preserved':sha(a.model)==h,'verifier_sha256':sha(__file__),'runtime':App.Version(),'seconds':time.time()-start,'physical_fit_and_strength':'NOT RUN','minimum_wall_scope':'Selected sections only; not whole-model minimum-wall certification','historical_accuracy_scope':'These are manufacturing model dimensions, including explicitly inferred sections.'}
 a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,indent=2)+'\n');print('INTERFACES',result['status'],len(checks),'probes',result['seconds'],flush=True);return 0 if result['status']=='PASS' else 1
if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--model',type=Path,default=ROOT/'BR_Plasmor_OBA_R01.FCStd');ap.add_argument('--manifest',type=Path,default=ROOT/'records/build_manifest.json');ap.add_argument('--report',type=Path,default=ROOT/'records/independent_conversion_interfaces.json');a=ap.parse_args()
 try:code=main(a)
 except Exception as exc:
  r={'status':'FAIL','error':repr(exc),'traceback':traceback.format_exc()};a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r),flush=True);code=1
 sys.stdout.flush();sys.stderr.flush();os._exit(code)
