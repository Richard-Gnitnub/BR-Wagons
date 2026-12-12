#!/usr/bin/env python3
"""Remove measured exact duplicate-vertex float32 facets; change no coordinates.

Distinct-vertex collinear facets and non-finite coordinates cause failure, not
repair. The separate all-part mesh audit must prove the resulting topology.
Retain earlier cleanup evidence only when its output hash still matches.
"""
from pathlib import Path
import struct,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parent
DT=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('attr','<u2')])
sha=lambda b:hashlib.sha256(b).hexdigest()
record_path=ROOT/'stl_rounding_cleanup.json'
old=json.loads(record_path.read_text()) if record_path.exists() else {}
prior={x['file']:x for x in old.get('files',[])}
boundary_path=ROOT/'stl_boundary_seam_cleanup.json'
boundary=json.loads(boundary_path.read_text()) if boundary_path.exists() else {}
boundary_files={x['file']:x for x in boundary.get('files',[])}
report={'operation':'Drop only measured exact duplicate-vertex float32 triangles; retain all surviving 50-byte facet records unchanged',
        'scope':'STL representation only; no native geometry or coordinate change; independent closed two-manifold audit required',
        'files':[],'audited_files':[],'removed_on_this_run':0}
plans=[]
for folder in ['STL','render_meshes']:
 for path in sorted((ROOT/folder).glob('*.stl')):
  raw=path.read_bytes()
  if len(raw)<84:raise ValueError('Truncated STL '+str(path))
  n=struct.unpack_from('<I',raw,80)[0]
  if len(raw)!=84+50*n:raise ValueError('Not binary STL '+str(path))
  a=np.frombuffer(raw,DT,offset=84,count=n);v=a['v']
  if not np.isfinite(v).all():raise RuntimeError('Non-finite STL coordinates '+path.name)
  duplicate=(np.all(v[:,0]==v[:,1],axis=1)|np.all(v[:,1]==v[:,2],axis=1)|np.all(v[:,0]==v[:,2],axis=1))
  vd=v.astype(np.float64);cross=np.cross(vd[:,1]-vd[:,0],vd[:,2]-vd[:,0])
  collinear=np.all(cross==0,axis=1)&~duplicate
  if np.any(collinear):raise RuntimeError('Distinct-vertex zero-area facets require investigation: '+path.name+' '+str(np.flatnonzero(collinear).tolist()))
  ids=np.flatnonzero(duplicate);relative=str(path.relative_to(ROOT));input_hash=sha(raw)
  audit={'file':relative,'input_sha256':input_hash,'triangles_before':n,'detected_duplicate_vertex_triangles':len(ids),'distinct_vertex_zero_area_triangles':0,'finite_coordinates':True}
  if len(ids):
   cleaned=raw[:80]+struct.pack('<I',n-len(ids))+a[~duplicate].tobytes()
   entry={'file':relative,'triangles_before':n,'triangles_after':n-len(ids),'removed_indices':ids.tolist(),'original_sha256':input_hash,'cleaned_sha256':sha(cleaned),'surviving_facet_bytes_unchanged':True}
   report['files'].append(entry);plans.append((path,input_hash,cleaned));report['removed_on_this_run']+=len(ids)
   audit.update(output_sha256=entry['cleaned_sha256'],triangles_after=n-len(ids))
  else:
   previous=prior.get(relative)
   bridge=boundary_files.get(relative,{})
   if previous and (previous.get('cleaned_sha256')==input_hash or
      (previous.get('cleaned_sha256')==bridge.get('before_sha256') and input_hash==bridge.get('after_sha256'))):report['files'].append(previous)
   audit.update(output_sha256=input_hash,triangles_after=n)
  report['audited_files'].append(audit)
# Complete the read-only inspection before applying bounded facet removals.
for path,expected,cleaned in plans:
 if sha(path.read_bytes())!=expected:raise RuntimeError('STL changed during cleanup '+path.name)
 path.write_bytes(cleaned)
 if path.read_bytes()!=cleaned:raise RuntimeError('STL write/readback mismatch '+path.name)
manifest=json.loads((ROOT/'build_manifest.json').read_text())
entries={x['file']:x for x in report['files']}
for part in manifest['parts']:
 path=ROOT/'STL'/part['stl'];part['triangles']=struct.unpack_from('<I',path.read_bytes(),80)[0]
 part.pop('stl_rounding_cleanup',None)
 item=entries.get(str(path.relative_to(ROOT)))
 if item:part['stl_rounding_cleanup']=str(item['triangles_before']-item['triangles_after'])+' measured exact duplicate-vertex float32 triangles removed; surviving facet records unchanged'
manifest['stl_rounding_cleanup_record']='stl_rounding_cleanup.json'
(ROOT/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
report['status']='PASS';report['total_recorded_removed_triangles']=sum(x['triangles_before']-x['triangles_after'] for x in report['files'])
record_path.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'audit':'PASS','audited_files':len(report['audited_files']),'changed_files_this_run':len(plans),'removed_triangles_this_run':report['removed_on_this_run'],'total_recorded_removed_triangles':report['total_recorded_removed_triangles']}),flush=True)
