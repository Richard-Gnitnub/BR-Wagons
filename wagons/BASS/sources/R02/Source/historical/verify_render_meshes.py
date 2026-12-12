#!/usr/bin/env python3
"""Read the saved Blender scene and prove it contains the final STL triangles.

Run: blender -b --python verify_render_meshes.py
Uses exact float32 coordinates with signed zero normalised, canonical cyclic
vertex ordering and sorted triangle records. Winding reversal is not ignored.
"""
import hashlib,json,struct
from pathlib import Path
import bpy
import numpy as np

ROOT=Path(__file__).resolve().parent
mf=json.loads((ROOT/'build_manifest.json').read_text())
raw=json.loads((ROOT/'render_scene.json').read_text());specs=raw['objects'] if isinstance(raw,dict) else raw
path=ROOT/'renders'/(mf['model']+'_Presentation.blend')
sha=lambda data:hashlib.sha256(data).hexdigest()
before=sha(path.read_bytes());bpy.ops.wm.open_mainfile(filepath=str(path))
DT=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('attr','<u2')])


def triangle_hash(vertices):
    v=np.asarray(vertices,dtype='<f4').copy();v[v==0]=0
    if not np.isfinite(v).all():raise ValueError('Non-finite mesh coordinate')
    n=len(v);rows=np.arange(n);index=np.zeros(n,dtype=np.int32)
    chosen=v[:,0].copy()
    for i in [1,2]:
        candidate=v[:,i]
        less=(candidate[:,0]<chosen[:,0])|((candidate[:,0]==chosen[:,0])&
             ((candidate[:,1]<chosen[:,1])|((candidate[:,1]==chosen[:,1])&(candidate[:,2]<chosen[:,2]))))
        index[less]=i;chosen[less]=candidate[less]
    canonical=np.stack([v[rows,index],v[rows,(index+1)%3],v[rows,(index+2)%3]],axis=1)
    records=np.ascontiguousarray(canonical).reshape(-1,9).view(np.dtype('V36')).reshape(-1);records.sort()
    return sha(records.tobytes())


report={'model':mf['model'],'blend_file':str(path.relative_to(ROOT)),'blend_sha256':before,
        'method':'Exact float32 oriented triangle multiset comparison; cyclic start vertex and signed zero normalised; no winding reversal allowed.',
        'parts':[],'blender_version':bpy.app.version_string}
for spec in specs:
    name=spec['name'];obj=bpy.data.objects.get(name)
    if obj is None or obj.type!='MESH':raise RuntimeError('Missing Blender mesh '+name)
    stl=ROOT/spec['mesh_file'];data=stl.read_bytes();count=struct.unpack_from('<I',data,80)[0]
    if len(data)!=84+50*count:raise ValueError('Invalid binary STL')
    triangles=np.frombuffer(data,DT,offset=84,count=count)['v']
    mesh=obj.data
    totals=np.empty(len(mesh.polygons),dtype=np.int32);mesh.polygons.foreach_get('loop_total',totals)
    if not np.all(totals==3):raise RuntimeError('Non-triangular saved mesh '+name)
    coordinates=np.empty(len(mesh.vertices)*3,dtype=np.float32);mesh.vertices.foreach_get('co',coordinates)
    indices=np.empty(len(mesh.loops),dtype=np.int32);mesh.loops.foreach_get('vertex_index',indices)
    imported=coordinates.reshape(-1,3)[indices].reshape(-1,3,3)
    smooth=np.empty(len(mesh.polygons),dtype=np.bool_);mesh.polygons.foreach_get('use_smooth',smooth)
    matrix=np.asarray(obj.matrix_world,dtype=np.float64)
    checks={'triangle_count_equal':len(imported)==count,
            'exact_oriented_triangle_multiset_equal':triangle_hash(imported)==triangle_hash(triangles),
            'flat_faces':not np.any(smooth),'no_modifiers':len(obj.modifiers)==0,
            'assembled_transform_identity':np.array_equal(matrix,np.eye(4)),
            'saved_input_hash_matches_final_stl':obj.get('source_sha256')==sha(data)}
    item={'name':name,'triangles':count,'stl_sha256':sha(data),'checks':checks,
          'status':'PASS' if all(checks.values()) else 'FAIL'}
    report['parts'].append(item);print(item['status'],'RENDER_MESH',name,count,flush=True)
expected={x['name'] for x in specs}
collection=bpy.data.collections.get('EXACT_EXPORTED_GEOMETRY')
report['exact_part_collection_names']=collection is not None and {x.name for x in collection.objects}==expected
report['blend_file_unchanged']=sha(path.read_bytes())==before
report['status']='PASS' if report['exact_part_collection_names'] and report['blend_file_unchanged'] and all(x['status']=='PASS' for x in report['parts']) else 'FAIL'
(ROOT/'render_mesh_integrity.json').write_text(json.dumps(report,indent=2)+'\n')
print('RENDER_MESH_INTEGRITY',report['status'],flush=True)
if report['status']!='PASS':raise SystemExit(1)
