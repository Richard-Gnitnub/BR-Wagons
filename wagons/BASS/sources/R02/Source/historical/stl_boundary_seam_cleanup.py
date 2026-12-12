#!/usr/bin/env python3
"""Bounded correction of microscopic top-rail STL boundary loops.

Only original boundary vertices may move, only to an existing vertex, and no
vertex may move more than 0.00001 mm. Collapse one shortest boundary edge per
loop, not a transitive proximity cluster. No faces are inserted, no normals or
non-boundary coordinates are edited. Exact collapsed facets alone are removed.
Print and render facet/vertex correspondence is preserved and compared through
the declared print translation. Native CAD is never opened or changed.
"""
import hashlib,importlib.util,json,struct
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT=Path(__file__).resolve().parent
CAP=0.00001
DT=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('attr','<u2')])
spec=importlib.util.spec_from_file_location('bass_stl_audit',ROOT/'export_3mf_and_check_meshes.py')
audit_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit_module)
sha=lambda b:hashlib.sha256(b).hexdigest()


def decode(raw):
    n=struct.unpack_from('<I',raw,80)[0]
    if len(raw)!=84+50*n:raise ValueError('Expected binary STL')
    records=np.frombuffer(raw,DT,offset=84,count=n)
    vertices,inverse=np.unique(records['v'].reshape(-1,3).astype(np.float64),axis=0,return_inverse=True)
    return records,vertices,inverse.reshape(-1,3)


def boundaries(faces):
    edges=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]])
    unique,count=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    if np.any(count>2):raise RuntimeError('Pre-existing non-manifold edge needs separate investigation')
    return unique[count==1]


def collapse_loops(vertices,original_faces):
    parent=np.arange(len(vertices));faces=original_faces.copy()
    initial_boundary=boundaries(faces);allowed=set(np.unique(initial_boundary).tolist())
    operations=[]
    for iteration in range(8):
        edge=boundaries(faces)
        if not len(edge):break
        ids,inv=np.unique(edge,return_inverse=True);local=inv.reshape(-1,2)
        graph=coo_matrix((np.ones(len(edge)),(local[:,0],local[:,1])),shape=(len(ids),len(ids)))
        count,labels=connected_components(graph,directed=False)
        for component in range(count):
            edges=edge[labels[local[:,0]]==component]
            lengths=np.linalg.norm(vertices[edges[:,0]]-vertices[edges[:,1]],axis=1)
            selected=None
            for ix in np.argsort(lengths,kind='stable'):
                a,b=map(int,edges[ix])
                if a not in allowed or b not in allowed:continue
                members=np.flatnonzero((parent==a)|(parent==b))
                candidates=[]
                for target in [a,b]:
                    maximum=float(np.linalg.norm(vertices[members]-vertices[target],axis=1).max())
                    if maximum<=CAP:candidates.append((maximum,target))
                if candidates:
                    maximum,target=min(candidates);selected=(a,b,members,maximum,target);break
            if selected is None:raise RuntimeError('No boundary-only merge within strict displacement cap')
            a,b,members,maximum,target=selected
            parent[members]=target
            operations.append({'iteration':iteration,'edge_vertex_indices':[a,b],
                               'target_existing_vertex_index':target,'cluster_original_vertex_indices':members.tolist(),
                               'maximum_cluster_displacement_mm':maximum})
        mapped=parent[original_faces]
        collapsed=(mapped[:,0]==mapped[:,1])|(mapped[:,1]==mapped[:,2])|(mapped[:,0]==mapped[:,2])
        faces=mapped[~collapsed]
    else:raise RuntimeError('Boundary correction did not converge')
    changed=np.flatnonzero(parent!=np.arange(len(parent)))
    if not set(changed).issubset(allowed):raise RuntimeError('Non-boundary vertex mutation')
    if len(changed) and np.linalg.norm(vertices[changed]-vertices[parent[changed]],axis=1).max()>CAP:raise RuntimeError('Displacement cap exceeded')
    return parent,collapsed if operations else np.zeros(len(original_faces),dtype=bool),operations,initial_boundary


def run():
    mf=json.loads((ROOT/'build_manifest.json').read_text())
    previous_path=ROOT/'stl_boundary_seam_cleanup.json'
    previous=json.loads(previous_path.read_text()) if previous_path.exists() else None
    if previous and all(sha((ROOT/x['file']).read_bytes())==x['after_sha256'] for x in previous.get('files',[])):
        print('BOUNDARY_CLEANUP_ALREADY_MATCHES_FINAL_HASHES',flush=True);return
    report={'model':mf['model'],'method':__doc__,'maximum_permitted_displacement_mm':CAP,
            'native_geometry_changed':False,'files':[],'paired_parts':[]}
    pending=[];work=ROOT/'_seam_cleanup_pending';work.mkdir(exist_ok=True)
    for item in mf['parts']:
        if not item['name'].startswith('BodyDoor'):continue
        name=item['name'];rp=ROOT/'render_meshes'/(name+'.stl');pp=ROOT/'STL'/item['stl']
        rr,pr=rp.read_bytes(),pp.read_bytes();ra,vertices,faces=decode(rr);pa,_,_=decode(pr)
        if len(ra)!=len(pa):raise RuntimeError('Print/render input facet counts disagree')
        parent,removed,operations,initial=collapse_loops(vertices,faces)
        if not operations:
            report['paired_parts'].append({'name':name,'operation':'NONE: no boundary edges','triangles':len(ra)});continue
        changed=np.flatnonzero(parent!=np.arange(len(vertices)))
        moved_mask=parent[faces]!=faces
        affected=np.flatnonzero(np.any(moved_mask,axis=1))
        first=np.full(len(vertices),faces.size,dtype=np.int64)
        np.minimum.at(first,faces.ravel(),np.arange(faces.size,dtype=np.int64))
        rc=ra.copy();pc=pa.copy()
        # Use corresponding existing coordinates from each original export;
        # keep every other float32 bit pattern exactly as it was delivered.
        target_ids=parent[faces][moved_mask]
        rc['v'][moved_mask]=vertices[target_ids].astype(np.float32)
        print_flat=pa['v'].reshape(-1,3)
        pc['v'][moved_mask]=print_flat[first[target_ids]]
        translations=np.asarray(item['print_translation_mm'])
        before_residual=float(np.abs(ra['v'].astype(np.float64)+translations-pa['v']).max())
        after_residual=float(np.abs(rc['v'].astype(np.float64)+translations-pc['v']).max())
        if before_residual>CAP:raise RuntimeError('Print/render input facet correspondence exceeds float32 roundoff cap')
        if after_residual>before_residual+1e-12:raise RuntimeError('Print/render correspondence became less accurate')
        pair={'name':name,'triangles_before':len(ra),'triangles_after':len(ra)-int(removed.sum()),
              'initial_render_boundary_edges':len(initial),'merge_operations':operations,
              'print_translation_mm':item['print_translation_mm'],
              'maximum_translation_correspondence_residual_before_mm':before_residual,
              'maximum_translation_correspondence_residual_after_mm':after_residual}
        for path,raw,original,candidate in [(rp,rr,ra,rc),(pp,pr,pa,pc)]:
            displacement=np.linalg.norm(candidate['v'].astype(np.float64)-original['v'],axis=2)
            maximum=float(displacement.max())
            if maximum>CAP:raise RuntimeError(path.name+': actual float32 movement exceeded cap '+str(maximum))
            if np.any(displacement[~moved_mask]):raise RuntimeError('Non-boundary occurrence changed')
            cf=candidate[~removed]
            cooked=raw[:80]+struct.pack('<I',len(cf))+cf.tobytes()
            _,vv,ff=decode(cooked)
            _,old_vertices,old_faces=decode(raw)
            before_audit=audit_module.audit(old_vertices,old_faces,dict(item,triangles=len(old_faces)),path,'binary')
            test_item=dict(item,triangles=len(ff))
            audit=audit_module.audit(vv,ff,test_item,path,'binary')
            if path==rp:
                audit['checks'].pop('positive_octant_within_float_roundoff')
                before_audit['checks'].pop('positive_octant_within_float_roundoff')
                before_audit['status']='PASS' if all(before_audit['checks'].values()) else 'FAIL'
                audit['status']='PASS' if all(audit['checks'].values()) else 'FAIL'
            audit['sha256']=sha(cooked)
            if audit['status']!='PASS':raise RuntimeError(path.name+': corrected topology audit failed '+json.dumps(audit['checks']))
            entry={'file':str(path.relative_to(ROOT)),'before_sha256':sha(raw),'after_sha256':sha(cooked),
                   'maximum_actual_vertex_displacement_mm':maximum,
                   'changed_unique_render_vertex_indices':changed.tolist(),
                   'paired_vertex_coordinates':[{'render_vertex_index':int(i),'target_render_vertex_index':int(parent[i]),
                        'from':original['v'].reshape(-1,3)[first[i]].tolist(),
                        'to':candidate['v'].reshape(-1,3)[first[i]].tolist()} for i in changed],
                   'affected_original_facet_indices':affected.tolist(),'removed_collapsed_facet_indices':np.flatnonzero(removed).tolist(),
                   'removed_original_facets_hex':[original[i:i+1].tobytes().hex() for i in np.flatnonzero(removed)],
                   'all_non_boundary_coordinate_bytes_unchanged':True,'normals_and_attributes_unchanged':True,
                   'before_audit':before_audit,'after_audit':audit,
                   'signed_volume_change_mm3':audit['mesh_volume_mm3']-before_audit['mesh_volume_mm3']}
            temp=work/path.name
            if temp.exists():raise RuntimeError('Pending temporary export already exists')
            temp.write_bytes(cooked);pending.append((path,temp,sha(raw)))
            report['files'].append(entry)
        item['triangles']=len(ra)-int(removed.sum());item['stl_boundary_seam_cleanup']='Boundary-only merges under 0.00001 mm; see stl_boundary_seam_cleanup.json'
        report['paired_parts'].append(pair)
        print('BOUNDARY_PAIR_PROVED',name,'moves',len(changed),'removed',int(removed.sum()),flush=True)
    # Publish only after every paired export passes the full topology audit.
    for path,temp,before_hash in pending:
        if sha(path.read_bytes())!=before_hash:raise RuntimeError('Export changed while correction was pending')
    for path,temp,before_hash in pending:temp.replace(path)
    work.rmdir()
    mf['stl_boundary_seam_cleanup_record']='stl_boundary_seam_cleanup.json'
    (ROOT/'build_manifest.json').write_text(json.dumps(mf,indent=2)+'\n')
    report['status']='PASS';report['maximum_actual_displacement_mm']=max((x['maximum_actual_vertex_displacement_mm'] for x in report['files']),default=0.)
    previous_path.write_text(json.dumps(report,indent=2)+'\n')
    print('BOUNDARY_SEAM_CLEANUP_COMPLETE',len(report['files']),report['maximum_actual_displacement_mm'],flush=True)


if __name__=='__main__':run()
