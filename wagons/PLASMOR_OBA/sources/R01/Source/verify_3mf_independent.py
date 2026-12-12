#!/usr/bin/env python3
"""Strict readback of actual geometry-only 3MF files, independent of their writer.

Run in Python with lib3mf, NumPy and SciPy. This does not slice, repair, support
or modify meshes. An optional explicit build envelope is a geometric check.
"""
from pathlib import Path
import argparse,hashlib,json,math,struct,zipfile,xml.etree.ElementTree as ET
import lib3mf
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'

def stl_triangles(path):
 data=Path(path).read_bytes()
 if len(data)>=84:
  count=struct.unpack_from('<I',data,80)[0]
  if len(data)==84+50*count:
   dtype=np.dtype([('normal','<f4',3),('vertices','<f4',(3,3)),('attribute','<u2')])
   return np.frombuffer(data,offset=84,count=count,dtype=dtype)['vertices'].astype(np.float64)
 points=[]
 for line in data.decode('ascii').splitlines():
  words=line.split()
  if words and words[0].lower()=='vertex':points.append([float(x) for x in words[1:4]])
 return np.asarray(points,dtype=np.float64).reshape(-1,3,3)

def triangle_signature(triangles):
 # Canonical cyclic rotation preserves winding. Quantisation is for comparison
 # only and does not alter either file or any validated geometry.
 q=np.rint(triangles*1e6).astype(np.int64)
 keys=np.lexsort((q[:,:,2],q[:,:,1],q[:,:,0]),axis=1)[:,0]
 q=np.take_along_axis(q,((np.arange(3)[None,:]+keys[:,None])%3)[:,:,None],axis=1)
 flat=q.reshape(-1,9)
 order=np.lexsort(tuple(flat[:,k] for k in range(8,-1,-1)))
 return flat[order]

def audit(path,envelope=None,min_gap=0,layout=None,project_root=None):
 path=Path(path);wrapper=lib3mf.get_wrapper();model=wrapper.CreateModel();reader=model.QueryReader('3mf');reader.SetStrictModeActive(True);reader.ReadFromFile(str(path));warnings=[reader.GetWarning(i) for i in range(reader.GetWarningCount())]
 iterator=model.GetMeshObjects();objects=[];geometries={}
 while iterator.MoveNext():
  obj=iterator.GetCurrentMeshObject();v=np.array([list(q.Coordinates) for q in obj.GetVertices()],dtype=np.float64);f=np.array([list(q.Indices) for q in obj.GetTriangleIndices()],dtype=np.int32)
  if len(v)==0 or len(f)==0:raise ValueError('Empty mesh object '+obj.GetName())
  e=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]);g=coo_matrix((np.ones(len(e),dtype=np.int8),(e[:,0],e[:,1])),shape=(len(v),len(v))).tocsr();components=int(connected_components(g,directed=False,return_labels=False))
  used=np.unique(f).size;unused=len(v)-used
  areas2=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1);degenerate=int(np.count_nonzero(areas2<1e-12))
  duplicates=len(f)-len(np.unique(np.sort(f,axis=1),axis=0));centre=(v.min(axis=0)+v.max(axis=0))/2;w=v-centre
  products=np.einsum('ij,ij->i',w[f[:,0]],np.cross(w[f[:,1]],w[f[:,2]]));volume=math.fsum(float(x) for x in products)/6
  rec={'resource_id':int(obj.GetResourceID()),'name':obj.GetName(),'vertices':len(v),'triangles':len(f),'components':components,'unused_vertices':int(unused),'degenerate_triangles':degenerate,'duplicate_triangles':int(duplicates),'volume_mm3':volume,'bbox_mm':[v.min(axis=0).tolist(),v.max(axis=0).tolist()],'manifold_and_oriented':bool(obj.IsManifoldAndOriented()),'valid_object':bool(obj.IsValid())}
  if layout is not None:
   source=next((i for i in layout['items'] if i['id']==rec['name']),None)
   if source is None:
    rec['source_stl_comparison']={'status':'FAIL','reason':'No corresponding layout manifest instance'}
   else:
    source_path=project_root/source['stl'];triangles=stl_triangles(source_path)
    same=len(triangles)==len(f) and np.array_equal(triangle_signature(v[f]),triangle_signature(triangles))
    rec['source_stl_comparison']={'status':'PASS' if same else 'FAIL','file':str(source_path),'sha256':hashlib.sha256(source_path.read_bytes()).hexdigest(),'method':'Compare every oriented triangle after canonical cyclic rotation and 1e-6 mm coordinate quantisation for comparison only. STL data read independently, without FreeCAD or exporter import.','triangles':len(triangles),'same_oriented_triangles':bool(same)}
  rec['status']='PASS' if components==1 and unused==0 and degenerate==0 and duplicates==0 and volume>0 and rec['manifold_and_oriented'] and rec['valid_object'] and rec.get('source_stl_comparison',{}).get('status','PASS')=='PASS' else 'FAIL';objects.append(rec);geometries[rec['resource_id']]=v
 with zipfile.ZipFile(path) as z:
  names=z.namelist();models=[n for n in names if n.lower().endswith('.model')]
  if len(models)!=1:raise ValueError('Expected one model resource for this project; found '+repr(models))
  root=ET.fromstring(z.read(models[0]));build=root.find('{'+NS+'}build');resources=root.find('{'+NS+'}resources');items=[]
  for b in build:
   ident=int(b.attrib['objectid']);values=[float(x) for x in b.attrib.get('transform','1 0 0 0 1 0 0 0 1 0 0 0').split()]
   if len(values)!=12:raise ValueError('3MF transform requires 12 values')
   m=np.asarray(values).reshape(4,3);v=geometries[ident]@m[:3]+m[3];items.append({'resource_id':ident,'transform':values,'bbox_mm':[v.min(axis=0).tolist(),v.max(axis=0).tolist()],'determinant':float(np.linalg.det(m[:3])),'maximum_orthonormal_error':float(np.abs(m[:3]@m[:3].T-np.eye(3)).max())})
  # These authored layouts are intentionally restricted to mesh resources. No
  # prepared printer job or application-specific configuration is accepted.
  resource_kinds=[r.tag.split('}')[-1] for r in resources]
 all_min=np.min([i['bbox_mm'][0] for i in items],axis=0);all_max=np.max([i['bbox_mm'][1] for i in items],axis=0);gaps=[];violations=[]
 for k,a in enumerate(items):
  for b in items[k+1:]:
   ax=np.asarray(a['bbox_mm']);bx=np.asarray(b['bbox_mm']);dx=max(ax[0,0]-bx[1,0],bx[0,0]-ax[1,0],0);dy=max(ax[0,1]-bx[1,1],bx[0,1]-ax[1,1],0);gap=math.hypot(dx,dy);gaps.append(gap)
   if gap<min_gap-1e-6:violations.append({'a':a['resource_id'],'b':b['resource_id'],'xy_bbox_gap_mm':gap})
 checks={'millimetre_units':root.attrib.get('unit')=='millimeter','strict_read_no_warnings':not warnings,'all_meshes_valid_single_components':all(x['status']=='PASS' for x in objects),'only_mesh_object_resources':all(k=='object' for k in resource_kinds),'one_build_item_per_mesh':len(items)==len(objects) and sorted(i['resource_id'] for i in items)==sorted(geometries),'rigid_positive_transforms':all(abs(i['determinant']-1)<1e-6 and i['maximum_orthonormal_error']<1e-6 for i in items),'geometry_nonnegative':bool((all_min>=-1e-5).all()),'requested_minimum_xy_gap':not violations}
 if envelope:checks['inside_requested_envelope']=bool((all_max<=np.asarray(envelope)+1e-5).all())
 if layout is not None:
  checks['all_expected_names_present_once']=sorted(x['name'] for x in objects)==sorted(i['id'] for i in layout['items'])
  edge=layout['edge_allowance_per_side_mm'];margin=layout['part_support_or_brim_margin_per_side_mm'];lift=layout['support_height_allowance_mm'];bed=np.asarray(layout['bed_mm'])
  checks['bed_edge_and_support_reservations']=all(i['bbox_mm'][0][0]>=edge+margin-1e-5 and i['bbox_mm'][0][1]>=edge+margin-1e-5 and i['bbox_mm'][1][0]<=bed[0]-edge-margin+1e-5 and i['bbox_mm'][1][1]<=bed[1]-edge-margin+1e-5 and abs(i['bbox_mm'][0][2]-lift)<=1e-5 and i['bbox_mm'][1][2]<=bed[2]+1e-5 for i in items)
  byname={i['id']:i for i in layout['items']};byresource={r['resource_id']:r['name'] for r in objects}
  checks['actual_transforms_match_recorded_proposals']=all(max(abs(a-b) for a,b in zip(i['transform'],map(float,byname[byresource[i['resource_id']]]['transform'].split())))<1e-8 for i in items)
 return {'file':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'reader':'lib3mf strict reader; actual saved ZIP/XML build transforms; independent graph connectivity and signed-volume calculation','lib3mf_version':list(wrapper.GetLibraryVersion()),'status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,'warnings':warnings,'objects':objects,'build_items':items,'build_bbox_mm':[all_min.tolist(),all_max.tolist()],'envelope_mm':envelope,'requested_minimum_xy_gap_mm':min_gap,'actual_minimum_xy_gap_mm':min(gaps) if gaps else None,'gap_violations':violations,'slicing_supports_and_machine_job':'NOT RUN; geometry-only archive','global_triangle_self_intersection_search':'NOT RUN; manifoldness, orientation, degeneracy, duplication and connectivity checked'}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('files',type=Path,nargs='*');ap.add_argument('--report',type=Path,required=True);ap.add_argument('--envelope',type=float,nargs=3);ap.add_argument('--min-gap',type=float,default=0);ap.add_argument('--export-manifest',type=Path);ap.add_argument('--root',type=Path);args=ap.parse_args();records=[];layouts={};project_root=args.root
 if args.export_manifest:
  export=json.loads(args.export_manifest.read_text());project_root=(project_root or args.export_manifest.parent.parent).resolve();layouts={str((project_root/p['file']).resolve()):p for p in export['layouts']}
  if not args.files:args.files=[Path(p) for p in layouts]
 if not args.files:raise ValueError('Supply files or an export manifest containing layouts')
 for p in args.files:
  layout=layouts.get(str(p.resolve()))
  try:records.append(audit(p,args.envelope or (layout['bed_mm'] if layout else None),args.min_gap or (layout['part_gap_total_mm'] if layout else 0),layout,project_root))
  except Exception as e:records.append({'file':str(p),'status':'FAIL','error':repr(e)})
 overall={'status':'PASS' if all(r['status']=='PASS' for r in records) else 'FAIL','files':records}
 if args.export_manifest:
  wanted=sorted(i['id'] for i in export['parts']);found=sorted(o['name'] for r in records for o in r.get('objects',[]));overall['all_printable_instances_present_once']=wanted==found
  overall['export_manifest_sha256']=hashlib.sha256(args.export_manifest.read_bytes()).hexdigest()
  if wanted!=found:overall['status']='FAIL'
 args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(overall,indent=2)+'\n');print(json.dumps({'files':len(records),'status':overall['status']}))
if __name__=='__main__':main()
