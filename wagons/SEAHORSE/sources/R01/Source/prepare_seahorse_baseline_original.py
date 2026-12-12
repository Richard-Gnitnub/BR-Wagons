"""Read accepted OCA T05, retain exact underframe and original high ends.
Only writes a temporary new file; never modifies the accepted original.
"""
import sys,json,time,hashlib,collections
from pathlib import Path
sys.path.extend(['/usr/lib/freecad/lib','/usr/lib/freecad/Mod'])
import FreeCAD as A,Part
root=Path('/workspace/scratch/195eb2a13b75')
source=root/'sources/baseline/OCA_Wagon_T05_Pack/OCA_Wagon_T05/OCA_Wagon_T05.FCStd'
out=root/'runtime_probe/Seahorse_Retained_Baseline.FCStd'
manifest=json.load(open(source.parent/'build_manifest.json'))
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
d=A.openDocument(str(source))
printed=['MainFrame','FixedCarrier','RockingCarrier','FixedLeftBearingHolder','FixedRightBearingHolder','RockerLeftBearingHolder','RockerRightBearingHolder','SolebarLeft','SolebarRight','BodyEndA','BodyEndB']
refs=manifest['reference_parts'];roots=printed+refs+['BearingFitCoupon','Parameters']
shapes={n:d.getObject(n).Shape.copy() for n in printed+refs+['BearingFitCoupon']}
keep=set();stack=[d.getObject(n) for n in roots]
while stack:
 o=stack.pop()
 if o.Name in keep:continue
 keep.add(o.Name);stack.extend(o.OutList)
removed=[o.Name for o in d.Objects if o.Name not in keep]
for o in reversed(d.Objects):
 if o.Name not in keep:d.removeObject(o.Name)
d.Label='Seahorse retained OCA T05 baseline — temporary construction source'
d.recompute()
result={'source':str(source),'source_sha256':source_hash,'temporary_output':str(out),'retained_physical_parts':printed,'reference_parts':refs,'coupon':'BearingFitCoupon','parameters':'Parameters','retained_count':len(d.Objects),'removed_count':len(removed),'removed_names':removed,'native_errors':[(o.Name,str(o.State)) for o in d.Objects if any(s in o.State for s in ['Invalid','Error'])],'types':dict(collections.Counter(o.TypeId for o in d.Objects)),'parts':{}}
for n in shapes:
 shape=d.getObject(n).Shape
 bb=shape.BoundBox; old=shapes[n]
 result['parts'][n]={'type':d.getObject(n).TypeId,'valid':shape.isValid(),'solids':len(shape.Solids),'volume_mm3':shape.Volume,'volume_delta_mm3':shape.Volume-old.Volume,'bounds_mm':[getattr(bb,k) for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax']],'bound_delta_mm':[getattr(bb,k)-getattr(old.BoundBox,k) for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax']]}
d.saveAs(str(out));A.closeDocument(d.Name)
d=A.openDocument(str(out));d.recompute();result['reopen_errors']=[(o.Name,str(o.State)) for o in d.Objects if any(s in o.State for s in ['Invalid','Error'])]
result['reopen_part_results']={n:{'valid':d.getObject(n).Shape.isValid(),'solids':len(d.getObject(n).Shape.Solids),'volume_delta_mm3':d.getObject(n).Shape.Volume-shapes[n].Volume} for n in shapes}
result['all_sketches_fully_constrained']=all(o.FullyConstrained for o in d.Objects if o.TypeId=='Sketcher::SketchObject')
result['sketch_count']=sum(o.TypeId=='Sketcher::SketchObject' for o in d.Objects)
result['custom_python_objects']=[o.Name for o in d.Objects if 'Python' in o.TypeId]
result['frozen_shape_objects']=[o.Name for o in d.Objects if o.TypeId in ('Part::Feature','PartDesign::Feature')]
A.closeDocument(d.Name)
result['source_unchanged']=source_hash==hashlib.sha256(source.read_bytes()).hexdigest()
result['output_sha256']=hashlib.sha256(out.read_bytes()).hexdigest()
result['PASS']=not result['native_errors'] and not result['reopen_errors'] and result['source_unchanged'] and result['all_sketches_fully_constrained'] and all(v['valid'] and v['solids']==1 and abs(v['volume_delta_mm3'])<1e-9 for v in result['parts'].values())
(root/'runtime_probe/seahorse_retained_baseline_verification.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k not in ['removed_names','parts','reopen_part_results']},indent=2))
print('END_A',result['parts']['BodyEndA']);print('END_B',result['parts']['BodyEndB'])
