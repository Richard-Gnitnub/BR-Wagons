#!/usr/bin/env python3
"""Read-only diagnosis of two coil volume discrepancies, using saved native BREP members."""
import hashlib,json,sys,time,xml.etree.ElementTree as ET,zipfile
from pathlib import Path
sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib']
import FreeCAD as App
import Part
root=Path(__file__).resolve().parents[3]
folder=Path(__file__).resolve().parent
sha=lambda path:hashlib.sha256(Path(path).read_bytes()).hexdigest()
provenance=json.loads((folder/'preservation.json').read_text())
checkpoint=json.loads((folder/'native_presentation_trial_checks_raw.json').read_text())
paths={'original':root/provenance['master']['file'],'trial':root/provenance['saved_trial']['file']}
expected={'original':provenance['master']['sha256'],'trial':provenance['saved_trial']['sha256']}
for kind,path in paths.items():
 if sha(path)!=expected[kind]:raise RuntimeError('Protected native differs: '+kind)
def bb(b):return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def geometry(shape):
 if shape.isNull() or not shape.Vertexes:return {'null':shape.isNull(),'empty':True,'solids':0,'shells':0,'faces':0,'edges':0,'vertices':0,'volume_mm3':0.0,'area_mm2':0.0,'valid':True,'bounds':'NOT APPLICABLE: empty native result'}
 return {'null':False,'shape_type':shape.ShapeType,'solids':len(shape.Solids),'shells':len(shape.Shells),'faces':len(shape.Faces),'edges':len(shape.Edges),'vertices':len(shape.Vertexes),'volume_mm3':shape.Volume,'area_mm2':shape.Area,'valid':bool(shape.isValid()),'optimal_bounds_mm':bb(shape.optimalBoundingBox()),'stored_bounds_mm':bb(shape.BoundBox)}
def read(kind,name):
 with zipfile.ZipFile(paths[kind]) as z:
  xml=ET.fromstring(z.read('Document.xml'));obj=xml.find("./ObjectData/Object[@name='%s']"%name)
  member=obj.find("./Properties/Property[@name='Shape']/Part").get('file');data=z.read(member)
  placement=obj.find("./Properties/Property[@name='Placement']/PropertyPlacement")
  pv=[float(placement.get(k)) for k in ['Px','Py','Pz','Q0','Q1','Q2','Q3']]
  if max(abs(v) for v in pv[:6])>1e-12 or abs(pv[6]-1)>1e-12:raise RuntimeError('Expected identity source placement')
  file=folder/(kind+'_'+name+'.brep');file.write_bytes(data)
  shape=Part.Shape();shape.read(str(file));loaded_volume=shape.Volume
  before=shape.exportBrepToString();before=before.encode() if isinstance(before,str) else before
  metrics=geometry(shape);after=shape.exportBrepToString();after=after.encode() if isinstance(after,str) else after
  return shape,dict(file=str(file.relative_to(root)),archive_member=member,raw_brep_sha256=sha(file),loaded_volume_before_validity=loaded_volume,volume_after_validity=shape.Volume,reserialised_sha_before_validity=hashlib.sha256(before).hexdigest(),reserialised_sha_after_validity=hashlib.sha256(after).hexdigest(),**metrics)
started=time.time();rows=[]
for name in ['FBT6_LA_AxleboxAndCoils','FBT6_LB_AxleboxAndCoils']:
 a,am=read('original',name);b,bm=read('trial',name)
 common=a.common(b);ab=a.cut(b);ba=b.cut(a)
 pieces=[s for s in [ab,ba] if not s.isNull()]
 symmetric=Part.Compound(pieces) if pieces else Part.Shape()
 cm,abm,bam,sm=[geometry(s) for s in [common,ab,ba,symmetric]]
 base=checkpoint['source_volumes_before'][name];restored=checkpoint['presentation_trial']['source_signatures_before'][name]['volume_mm3'];presented=checkpoint['presentation_trial']['source_signatures_during'][name]['volume_mm3']
 row={'id':name,'original':am,'trial':bm,'checkpoint_volumes':{'initial_mm3':base,'after_geometric_restore_mm3':restored,'during_presentation_mm3':presented,'restore_minus_initial_mm3':restored-base,'restore_relative_parts_per_million':(restored-base)/base*1e6,'presentation_only_delta_mm3':presented-restored},'maximum_optimal_bound_difference_mm':max(abs(x-y) for x,y in zip(am['optimal_bounds_mm'],bm['optimal_bounds_mm'])),'topology_counts_equal':all(am[k]==bm[k] for k in ['solids','shells','faces','edges','vertices']),'common':cm,'original_minus_trial':abm,'trial_minus_original':bam,'symmetric_difference':sm,'original_volume_minus_common_mm3':am['volume_mm3']-cm['volume_mm3'],'trial_volume_minus_common_mm3':bm['volume_mm3']-cm['volume_mm3'],'native_minimum_shape_distance_mm':a.distToShape(b)[0]}
 row['material_difference_detected']=sm['solids']>0 and abs(sm['volume_mm3'])>1e-9
 rows.append(row);print(name,'loaded volumes',am['volume_mm3'],bm['volume_mm3'],'bounds max',row['maximum_optimal_bound_difference_mm'],'common',cm['volume_mm3'],'cuts',abm['volume_mm3'],bam['volume_mm3'],'sym solids',sm['solids'],flush=True)
protected={k:sha(p)==expected[k] for k,p in paths.items()}
report={'schema':1,'status':'PASS' if all(protected.values()) else 'FAIL','status_scope':'Completed read-only diagnostic execution; inspect individual geometric comparisons before classifying the checker discrepancy.','native_inputs':[{'kind':k,'file':str(p.relative_to(root)),'sha256':expected[k],'preserved':protected[k]} for k,p in paths.items()],'raw_checkpoint_sha256':sha(folder/'native_presentation_trial_checks_raw.json'),'executed_diagnostic_sha256':sha(__file__),'FreeCAD_version':App.Version(),'shape_source':'Direct saved native BREP members; no full document opened, recompute, healing or mesh repair.','comparisons':rows,'seconds':time.time()-started,'physical_tests':'NOT RUN'}
(folder/'coil_geometry_comparison.json').write_text(json.dumps(report,indent=2)+'\n')
print('DIAGNOSTIC',report['status'],report['seconds'],flush=True)
