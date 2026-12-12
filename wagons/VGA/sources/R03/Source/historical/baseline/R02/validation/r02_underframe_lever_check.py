import sys,json,pathlib,traceback,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from native import App, Part, parameters, valid
from underframe import build_underframe
out=ROOT/'validation';out.mkdir(parents=True,exist_ok=True)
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
 for obj,prop,delta in [('UFrame','HandbrakePivotZ',0.30)]:
  oo=doc.getObject(obj);base=getattr(oo,prop).Value;report['chassis_volume_before_trial']=Part.getShape(r['parts']['chassis']).Volume;setattr(oo,prop,base+delta);doc.recompute()
  print('Checking mutation',obj,prop,flush=True)
  report['parameter_edits'].append({'parameter':obj+'.'+prop,'baseline':base,'candidate':base+delta,'chassis_volume':Part.getShape(r['parts']['chassis']).Volume,'all_parts_valid':all(valid(o) for o in r['parts'].values())})
  setattr(oo,prop,base);doc.recompute();report['chassis_volume_after_restore']=Part.getShape(r['parts']['chassis']).Volume
 print('Parameter edits complete',flush=True)
 report['coupling_sweep']=[]
 for angle in [-15,0,15]:
  doc.AssemblyControls.CouplingAngleA=angle;doc.AssemblyControls.CouplingAngleB=angle;doc.recompute()
  cs=Part.getShape(r['parts']['chassis']);sweep=[]
  for tag in ['A','B']:
   sh=Part.getShape(r['parts']['coupling_drawbar_'+tag]);sweep.append({'end':tag,'valid':sh.isValid(),'chassis_intersection_mm3':sh.common(cs).Volume,'rotation_rad':r['parts']['coupling_drawbar_'+tag].LinkPlacement.Rotation.Angle})
  report['coupling_sweep'].append({'angle_deg':angle,'results':sweep})
 doc.AssemblyControls.CouplingAngleA=0;doc.AssemblyControls.CouplingAngleB=0;doc.recompute()
 p=out/'r02_underframe_lever.FCStd';doc.saveAs(str(p));App.closeDocument(doc.Name);doc=App.openDocument(str(p));doc.recompute()
 report['save_reopen']={'objects':len(doc.Objects),'invalid_objects':[o.Name for o in doc.Objects if 'Invalid' in o.State]}
 def native_shape(n):return Part.getShape(doc.getObject(n),transform=True)
 def axis_centre(n,a):
  b=native_shape(n).BoundBox;return(getattr(b,a+'Min')+getattr(b,a+'Max'))/2
 lever=native_shape('HandbrakeLeverR');v=[v.Point.z for v in lever.Vertexes if abs(v.Point.x-lever.BoundBox.XMax)<1e-7]
 actual={'pivot_property_type':doc.UFrame.getTypeIdOfProperty('HandbrakePivotX'),
  'root_x_mm':axis_centre('HandbrakePivotR','X'),'root_z_mm':axis_centre('HandbrakePivotR','Z'),
  'grip_z_mm':(min(v)+max(v))/2,'horizontal_span_mm':lever.BoundBox.XLength,
  'lug_to_pivot_overlap_mm3':native_shape('HandbrakeRootLugR').common(native_shape('HandbrakePivotR')).Volume,
  'lug_to_solebar_overlap_mm3':native_shape('HandbrakeRootLugR').common(native_shape('UF_SolebarWebR')).Volume,
  'method':'Read reopened saved subsystem native B-rep bounding boxes, vertex coordinates and solid intersections; no parameter assignment or save.'}
 assert abs(actual['root_x_mm']+5.3)<1e-7 and abs(actual['root_z_mm']-5.85)<1e-7
 assert abs(actual['grip_z_mm']-11.7)<1e-7 and abs(actual['horizontal_span_mm']-17.3)<1e-7
 assert actual['lug_to_pivot_overlap_mm3']>1e-5 and actual['lug_to_solebar_overlap_mm3']>1e-5
 report['native_handbrake_confirmation']=actual
 report['source_sha256']=hashlib.sha256((ROOT/'source/underframe.py').read_bytes()).hexdigest()
 report['source_file']='source/underframe.py'
 report['scope']='Builder-assisted R02 underframe subsystem check; final whole-wagon independent checks govern delivery.'
 report['status']='PASS' if (not report['errors'] and not report['clashes'] and all(x['valid'] and x['solids']==1 for x in report['parts'].values()) and all(x['all_parts_valid'] for x in report['parameter_edits']) and not report['save_reopen']['invalid_objects']) else 'FAIL'
 (out/'r02_underframe_lever.json').write_text(json.dumps(report,indent=2))
 print(json.dumps(report,indent=2))
except Exception:
 traceback.print_exc()
 try:doc.saveAs(str(out/'r02_underframe_lever_FAILED.FCStd'))
 except:pass
 raise
