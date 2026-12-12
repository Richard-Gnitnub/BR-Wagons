import sys,pathlib,json
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from native import App,Part,parameters,valid
from underframe import build_underframe
out=pathlib.Path(__file__).resolve().parents[1]/'validation';out.mkdir(parents=True,exist_ok=True)
d=App.newDocument('SeparatedBallastUnderframe');parameters(d)
g=d.addObject('App::DocumentObjectGroup','UnderframeConstruction')
print('Building revised native underframe',flush=True);r=build_underframe(d,g)
report={'change':'Separate screw-clamped ballast well; chassis deck upper face flat. Earlier coupling sweep/bearing/wheelbase gates unchanged.','parts':{},'interfaces':{},'parameter_edits':[]}
for k,o in r['parts'].items():
 s=Part.getShape(o);report['parts'][k]={'valid':valid(o),'solids':len(s.Solids),'volume':s.Volume,'bounds':[s.BoundBox.XMin,s.BoundBox.YMin,s.BoundBox.ZMin,s.BoundBox.XMax,s.BoundBox.YMax,s.BoundBox.ZMax]}
for a,c in [('ballast_well','chassis'),('ballast_well','ballast_cover'),('ballast_cover','chassis')]:
 sa=Part.getShape(r['parts'][a]);sc=Part.getShape(r['parts'][c]);report['interfaces'][a+'__'+c]={'intersection_mm3':sa.common(sc).Volume,'distance_mm':sa.distToShape(sc)[0]}
report['deck_top_at_floor_z']=abs(Part.getShape(r['parts']['chassis']).BoundBox.ZMax-d.D.FloorZ.Value)<1e-8
report['well_bottom_at_floor_z']=abs(Part.getShape(r['parts']['ballast_well']).BoundBox.ZMin-d.D.FloorZ.Value)<1e-8
print('Checking relevant parameter changes',flush=True)
for obj,key,change in [('Fit','DeckThickness',0.2),('Fit','BallastDepth',1.0)]:
 o=d.getObject(obj);old=getattr(o,key).Value;setattr(o,key,old+change);d.recompute();checks={}
 for a,c in [('ballast_well','chassis'),('ballast_well','ballast_cover')]:checks[a+'__'+c]=Part.getShape(r['parts'][a]).common(Part.getShape(r['parts'][c])).Volume
 report['parameter_edits'].append({'parameter':obj+'.'+key,'baseline':old,'candidate':old+change,'all_parts_valid':all(valid(q) for q in r['parts'].values()),'interface_intersections_mm3':checks})
 setattr(o,key,old);d.recompute()
report['invalid_objects']=[o.Name for o in d.Objects if 'Invalid' in o.State]
report['object_count']=len(d.Objects)
d.saveAs(str(out/'Underframe_test.FCStd'))
(out/'underframe_ballast_separation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
