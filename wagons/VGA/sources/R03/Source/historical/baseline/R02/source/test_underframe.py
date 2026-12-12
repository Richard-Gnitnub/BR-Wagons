import sys,json,pathlib,traceback
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from native import App, Part, parameters, valid
from underframe import build_underframe
out=pathlib.Path(__file__).resolve().parents[1]/'validation';out.mkdir(parents=True,exist_ok=True)
doc=App.newDocument('UnderframeQualification');parameters(doc)
g=doc.addObject('App::DocumentObjectGroup','UnderframeConstruction')
try:
 print('Building native underframe',flush=True)
 r=build_underframe(doc,g)
 print('Native build complete; checking solids and interfaces',flush=True)
 report={'version':App.Version(),'parts':{},'errors':[],'references':{},'clashes':[]}
 for o in doc.Objects:
  if o.State and 'Invalid' in o.State:report['errors'].append({'name':o.Name,'state':str(o.State)})
 for k,o in r['parts'].items():
  sh=Part.getShape(o)
  report['parts'][k]={'valid':valid(o),'solids':len(sh.Solids),'volume':sh.Volume,'bounds':[sh.BoundBox.XMin,sh.BoundBox.YMin,sh.BoundBox.ZMin,sh.BoundBox.XMax,sh.BoundBox.YMax,sh.BoundBox.ZMax],'type':o.TypeId}
 for k,o in r['references'].items():
  sh=Part.getShape(o);report['references'][k]={'valid':sh.isValid(),'solids':len(sh.Solids),'volume':sh.Volume}
 names=list(r['parts'])
 for i,a in enumerate(names):
  sa=Part.getShape(r['parts'][a])
  for c in names[i+1:]:
   sb=Part.getShape(r['parts'][c]);ov=sa.common(sb).Volume
   if ov>1e-4:report['clashes'].append({'a':a,'b':c,'intersection_mm3':ov})
 for tag in ['A','B']:
  sw=Part.getShape(r['references']['wheelset_'+tag])
  for k,o in r['parts'].items():
   sh=Part.getShape(o);ov=sw.common(sh).Volume
   if ov>1e-4:report['clashes'].append({'a':'wheelset_'+tag,'b':k,'intersection_mm3':ov})
 print('Clash checks complete',flush=True)
 report['parameter_edits']=[]
 for obj,prop,delta in [('D','Wheelbase',2.0),('Fit','BearingSeatDiameter',0.10),('Fit','DeckThickness',0.2),('Fit','BallastDepth',1.0)]:
  oo=doc.getObject(obj);base=getattr(oo,prop).Value;setattr(oo,prop,base+delta);doc.recompute()
  report['parameter_edits'].append({'parameter':obj+'.'+prop,'baseline':base,'candidate':base+delta,'all_parts_valid':all(valid(o) for o in r['parts'].values())})
  setattr(oo,prop,base);doc.recompute()
 print('Parameter edits complete',flush=True)
 report['coupling_sweep']=[]
 for angle in [-15,0,15]:
  doc.AssemblyControls.CouplingAngleA=angle;doc.AssemblyControls.CouplingAngleB=angle;doc.recompute()
  cs=Part.getShape(r['parts']['chassis']);sweep=[]
  for tag in ['A','B']:
   sh=Part.getShape(r['parts']['coupling_drawbar_'+tag]);sweep.append({'end':tag,'valid':sh.isValid(),'chassis_intersection_mm3':sh.common(cs).Volume,'rotation_rad':r['parts']['coupling_drawbar_'+tag].LinkPlacement.Rotation.Angle})
  report['coupling_sweep'].append({'angle_deg':angle,'results':sweep})
 doc.AssemblyControls.CouplingAngleA=0;doc.AssemblyControls.CouplingAngleB=0;doc.recompute()
 p=out/'Underframe_test.FCStd';doc.saveAs(str(p));App.closeDocument(doc.Name);doc=App.openDocument(str(p));doc.recompute()
 report['save_reopen']={'objects':len(doc.Objects),'invalid_objects':[o.Name for o in doc.Objects if 'Invalid' in o.State]}
 (out/'underframe_test.json').write_text(json.dumps(report,indent=2))
 print(json.dumps(report,indent=2))
except Exception:
 traceback.print_exc()
 try:doc.saveAs(str(out/'Underframe_FAILED.FCStd'))
 except:pass
 raise
