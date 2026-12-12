"""Read-only donor inspection. Never saves an opened document."""
import os,sys,json,hashlib,time,collections
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad/lib')
import FreeCAD as App
import Part

family=sys.argv[1];path=Path(sys.argv[2]);out=Path(sys.argv[3])
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
t=time.time();before=digest(path)
d=App.openDocument(str(path));rc=d.recompute()
record={'family':family,'file':str(path),'sha256_before':before,'runtime':App.Version(),
 'occ_version':Part.OCC_VERSION,'scope':'Read-only open and ordinary recompute; donor parameter tests not rerun.',
 'object_count':len(d.Objects),'object_types':dict(collections.Counter(o.TypeId for o in d.Objects)),
 'recompute_return':rc,'errors':[],'groups':{},'parameters':[],'final_components':[],
 'links':[],'python_proxy_objects':[],'expressions_count':0}
finals=[]
for o in d.Objects:
 if 'Invalid' in o.State or 'Error' in o.State:record['errors'].append({'object':o.Name,'state':list(o.State),'status':o.getStatusString()})
 if hasattr(o,'Group'):record['groups'][o.Name]=[x.Name for x in o.Group]
 if 'Python' in o.TypeId:record['python_proxy_objects'].append({'name':o.Name,'type':o.TypeId})
 try:record['expressions_count']+=len(o.ExpressionEngine)
 except:pass
 if o.TypeId=='Spreadsheet::Sheet':
  for cell in o.getNonEmptyCells():
   alias=o.getAlias(cell)
   if alias:
    value=o.get(cell)
    dependents=[]
    for obj in d.Objects:
     try:
      for prop,expr in obj.ExpressionEngine:
       if o.Name+'.'+alias in expr or '<<'+o.Label+'>>.'+alias in expr:dependents.append([obj.Name,prop,expr])
     except:pass
    record['parameters'].append({'sheet':o.Name,'cell':cell,'alias':alias,'value':str(value),'direct_expression_references':len(dependents),'sample_dependencies':dependents[:3]})
 if o.TypeId=='App::Link':
  target=o.LinkedObject
  record['links'].append({'name':o.Name,'target':None if target is None else target.Name,'target_document':None if target is None else target.Document.Name})
 if hasattr(o,'PartID') and hasattr(o,'Shape') and o.TypeId!='App::Link':finals.append(o)
for gname in ['ComponentDefinitions','PrintableParts','SourceParts','Components','Parts','Parts_Definitions','Definitions']:
 g=d.getObject(gname)
 if g and hasattr(g,'Group'):finals.extend(o for o in g.Group if hasattr(o,'Shape') and o.TypeId!='App::Link')
if not finals:
 targets={v['target'] for v in record['links'] if v['target_document']==d.Name}
 finals=[d.getObject(n) for n in targets if n and hasattr(d.getObject(n),'Shape')]
for o in dict.fromkeys(finals):
 s=o.Shape;bb=s.optimalBoundingBox()
 record['final_components'].append({'name':o.Name,'label':o.Label,'type':o.TypeId,'part_id':getattr(o,'PartID',None),
  'valid':False if s.isNull() else s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,
  'bbox_mm':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]})
App.closeDocument(d.Name)
record['sha256_after']=digest(path);record['unchanged']=before==record['sha256_after'];record['seconds']=time.time()-t
out.write_text(json.dumps(record,indent=2))
print(json.dumps({k:record[k] for k in ['family','object_count','object_types','recompute_return','errors','python_proxy_objects','expressions_count','unchanged','seconds']}))
print('Components',len(record['final_components']),'valid',sum(x['valid'] for x in record['final_components']),'links',len(record['links']),'parameters',len(record['parameters']))
