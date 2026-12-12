import sys,os,json,hashlib,pathlib,zipfile
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,'/usr/lib/freecad/lib')
sys.path.append('/usr/share/freecad/Mod')
import FreeCAD as App, Part, Sketcher, PartDesign
ROOT=pathlib.Path('/dev/shm/ota_donor_audit')
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def box(s):
 b=s.optimalBoundingBox(False,False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def audit(tag,base,name,man):
 root=ROOT/base;p=root/name;h0=sha(p);doc=App.openDocument(str(p));doc.recompute();m=json.loads((root/man).read_text());rows=m.get('parts',None)
 if rows:spec=[(r.get('id',r.get('object_name','')),r.get('object_name',r.get('name','')),r.get('coupon',False)) for r in rows]
 else:spec=[(n,n,False) for n in m['printed_parts']]
 parts=[]
 for ident,n,coupon in spec:
  o=doc.getObject(n)
  if o is None:parts.append({'id':ident,'missing':n});continue
  s=o.Shape;parts.append({'id':ident,'object_name':n,'type':o.TypeId,'coupon':coupon,'valid':s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,'bbox_mm':box(s),'status':o.getStatusString()})
 pars={};sheet=doc.getObject('Parameters')
 if sheet:
  for c in sheet.getNonEmptyCells():
   alias=sheet.getAlias(c)
   if alias:
    try:v=getattr(sheet,alias);v=float(v.Value) if hasattr(v,'Value') else v
    except Exception:v=sheet.get(c)
    pars[alias]=str(v) if not isinstance(v,(str,float,int,bool)) else v
 errors=[{'name':o.Name,'state':list(o.State),'status':o.getStatusString()} for o in doc.Objects if any(x in o.State for x in ['Error','Invalid'])]
 sketches=[{'name':o.Name,'fully_constrained':o.FullyConstrained} for o in doc.Objects if o.TypeId=='Sketcher::SketchObject']
 sources=[{'path':str(p.relative_to(root)),'sha256':sha(p)} for p in root.rglob('*') if p.is_file() and p.suffix in ['.py','.FCMacro']]
 result={'path':str(p),'sha256_before':h0,'objects':len(doc.Objects),'links':len([o for o in doc.Objects if o.TypeId=='App::Link']),'custom_features':[o.Name for o in doc.Objects if o.TypeId.endswith('Python')],'errors':errors,'parameters':pars,'parts':parts,'sketches':sketches,'source_hashes':sources,'manifest':str(root/man)}
 App.closeDocument(doc.Name);result['sha256_after']=sha(p);result['preserved']=result['sha256_after']==h0
 print(tag,'objects',result['objects'],'parts',len(parts),'invalid',[x['id'] for x in parts if not x.get('valid')],flush=True)
 return result
out={'runtime':App.Version(),'occ':Part.OCC_VERSION,'method':'Fresh read-only open/recompute of actual saved donor documents. No builders imported; no donor files saved. Geometric and historical compatibility remains separate.','donors':{}}
if len(sys.argv)>1 and (ROOT/'native_donor_audit.json').exists():out=json.loads((ROOT/'native_donor_audit.json').read_text())
for tag,base,name,man in [('VDA','VDA/VDA_R01','VDA_R01.FCStd','evidence/build_manifest.json'),('VBB','VBB/VBB_R02','VBB_R02.FCStd','evidence/build_manifest.json'),('VBA','VBA/VBA_R01','VBA_R01.FCStd','records/build_manifest.json'),('OTA','OTA/OTA_112380_T01','OTA_112380_T01.FCStd','build_manifest.json'),('OCA','OCA/OCA_Wagon_T05','OCA_Wagon_T05.FCStd','build_manifest.json')]:
 if len(sys.argv)>1 and tag not in sys.argv[1:]:continue
 try:out['donors'][tag]=audit(tag,base,name,man)
 except Exception as e:out['donors'][tag]={'error':repr(e)};print(tag,repr(e),flush=True)
 (ROOT/'native_donor_audit.json').write_text(json.dumps(out,indent=2))
