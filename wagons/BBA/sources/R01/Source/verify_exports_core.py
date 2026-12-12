"""Independent actual-file readback for BBA STEP, STL and geometry-only 3MF.

Run after export_bba.py. Uses the final saved native master and exporter record.
Never repairs meshes, heals STEP, saves native CAD, or promotes digital results
into a physical-print/running claim. Repeated planar lattice STEP solids reuse
validity only after their complete translated face/wire/edge topology agrees
within 0.0000001 mm; this avoids repeated expensive grid isValid calls.
"""
from pathlib import Path
import os,sys,json,math,time,hashlib,zipfile,struct,collections,gc,subprocess,resource
import xml.etree.ElementTree as ET
os.environ.setdefault('UCX_VFS_ENABLE','n')
for p in ['/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib']:
    if p not in sys.path:sys.path.append(p)
import FreeCAD as App,Part,Mesh
import numpy as np
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    # Large assembly STEP files must not be copied into one Python bytes object.
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def bbox(shape):
    b=shape.optimalBoundingBox(False,False)
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def mesh_arrays(mesh):
    v,f=mesh.Topology
    return np.array([(p.x,p.y,p.z) for p in v],dtype=np.float64),np.array(f,dtype=np.int64)

def array_digest(v,f):
    h=hashlib.sha256();h.update(struct.pack('<QQ',len(v),len(f)))
    for p in v:h.update(struct.pack('<ddd',*map(float,p)))
    for t in f:h.update(struct.pack('<QQQ',*map(int,t)))
    return h.hexdigest()

def triangle_separation(a,b):
    """Separating-axis distance for two triangles, in millimetres.

    Plane normals and all edge cross-products are the standard non-coplanar
    triangle SAT axes. In-plane edge normals also cover coplanar triangles.
    A positive gap is a direct separating-plane certificate: the two closed
    triangles cannot intersect. The extra axes cannot create false separation.
    """
    ea=np.roll(a,-1,axis=0)-a;eb=np.roll(b,-1,axis=0)-b
    na=np.cross(ea[0],ea[1]);nb=np.cross(eb[0],eb[1])
    axes=[na,nb]+[np.cross(e,f) for e in ea for f in eb]
    axes += [np.cross(e,na) for e in ea]+[np.cross(e,nb) for e in eb]
    best=-float('inf')
    for axis in axes:
        length=np.linalg.norm(axis)
        if length<1e-14:continue
        axis=axis/length;pa=a@axis;pb=b@axis
        best=max(best,float(max(pa.min()-pb.max(),pb.min()-pa.max())))
    return best

def point_on_shared_simplex(point,shared,tolerance=1e-7):
    if len(shared)==1:return np.linalg.norm(point-shared[0])<=tolerance
    if len(shared)!=2:return False
    direction=shared[1]-shared[0];den=float(direction@direction)
    if not den:return False
    t=float((point-shared[0])@direction)/den
    return -tolerance<=t<=1+tolerance and np.linalg.norm(point-(shared[0]+t*direction))<=tolerance

def intersection_check(mesh,v,f):
    """Audit every FreeCAD reported pair; do not alter the exported mesh.

    FreeCAD 1.0 can flag disjoint cap/side triangles near small circular dots.
    The candidate API uses a broader tolerance than the actual exported gap.
    We retain its raw finding and accept each such pair only if an independent
    double-precision separating plane proves >1e-9 mm clearance, or the reported
    contact is confined to their indexed manifold edge/vertex. Any unresolved
    pair is a failure, with indices retained for inspection.
    """
    try:
        raw=bool(mesh.hasSelfIntersections())
        if not raw:return {'status':'PASS','raw_FreeCAD_hasSelfIntersections':False,
                           'reported_pairs':0,'unresolved_pairs':[]}
        reported=mesh.getSelfIntersections()
    except Exception as exc:return {'status':'NOT RUN','reason':str(exc)}
    seen=set();separations=[];adjacent=0;unresolved=[]
    for ia,ib,*ends in reported:
        key=tuple(sorted((int(ia),int(ib))))
        if key in seen:continue
        seen.add(key);gap=triangle_separation(v[f[ia]],v[f[ib]])
        if gap>1e-9:separations.append(gap);continue
        shared=v[list(set(f[ia])&set(f[ib]))]
        pts=[np.array((p.x,p.y,p.z)) for p in ends]
        if pts and all(point_on_shared_simplex(p,shared) for p in pts):adjacent+=1;continue
        unresolved.append({'triangle_indices':list(key),'maximum_separating_axis_gap_mm':gap})
    return {'status':'FAIL' if unresolved else 'PASS','raw_FreeCAD_hasSelfIntersections':raw,
            'reported_pairs':len(reported),'unique_reported_pairs':len(seen),
            'independently_separated_pairs':len(separations),'indexed_adjacency_contacts':adjacent,
            'smallest_proven_separation_mm':min(separations) if separations else None,
            'separation_tolerance_mm':1e-9,'adjacency_contact_tolerance_mm':1e-7,
            'unresolved_pairs':unresolved,
            'method':'All reported pairs audited with double-precision triangle separating axes; retained indexed edge/vertex contact only. No mesh repair or geometry change.'}

def mesh_topology(mesh):
    v,f=mesh_arrays(mesh)
    if not len(v) or not len(f):return {'status':'FAIL','reason':'empty mesh'}
    indices_valid=bool(np.all(f>=0) and np.all(f<len(v)))
    finite=bool(np.isfinite(v).all())
    if not indices_valid or not finite:return {'status':'FAIL','indices_valid':indices_valid,'finite':finite}
    a=v[f[:,0]];b=v[f[:,1]];c=v[f[:,2]]
    area2=np.linalg.norm(np.cross(b-a,c-a),axis=1)
    degenerates=int(np.sum(area2<1e-12))
    canonical=np.sort(f,axis=1);duplicate_faces=int(len(f)-len(np.unique(canonical,axis=0)))
    edges=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],axis=0)
    undirected=np.sort(edges,axis=1)
    _,inverse,counts=np.unique(undirected,axis=0,return_inverse=True,return_counts=True)
    orientation=np.bincount(inverse,weights=np.where(edges[:,0]<edges[:,1],1,-1))
    boundary=int(np.sum(counts==1));nonmanifold=int(np.sum(counts>2));misoriented=int(np.sum((counts==2)&(orientation!=0)))
    centre=v.mean(axis=0);va=a-centre;vb=b-centre;vc=c-centre
    volume=float(np.sum(np.einsum('ij,ij->i',va,np.cross(vb,vc)))/6.0)
    comps=int(mesh.countComponents());solid=bool(mesh.isSolid())
    intersection_review=intersection_check(mesh,v,f)
    self_intersections=True if intersection_review['status']=='FAIL' else (False if intersection_review['status']=='PASS' else None)
    ok=finite and indices_valid and not degenerates and not duplicate_faces and not boundary and not nonmanifold and not misoriented and solid and volume>0 and self_intersections is not True
    return {'status':'PASS' if ok else 'FAIL','vertices':len(v),'triangles':len(f),'edge_connected_components':comps,
            'boundary_edges':boundary,'nonmanifold_edges':nonmanifold,'inconsistent_edge_orientation':misoriented,
            'duplicate_faces':duplicate_faces,'degenerate_faces':degenerates,'finite_vertices':finite,'valid_indices':indices_valid,
            'FreeCAD_isSolid':solid,'self_intersections':self_intersections,
            'self_intersection_status':intersection_review['status'],'self_intersection_review':intersection_review,
            'signed_volume_mm3':volume,'bounds_mm':np.r_[v.min(axis=0),v.max(axis=0)].tolist(),
            'topology_sha256':array_digest(v,f)}


def planar_fingerprint(shape):
    """Complete planar face boundaries, translation-normalised, quantised 1e-7.

    Curved shapes deliberately return None and receive their own validity call.
    Outer/inner wire identity, edge connectivity and face orientation are kept.
    """
    faces=shape.Faces
    if not all(type(f.Surface).__name__=='Plane' for f in faces):return None
    b=shape.BoundBox;origin=(b.XMin,b.YMin,b.ZMin);records=[]
    def point(p):return tuple(round(q-o,7) for q,o in zip((p.x,p.y,p.z),origin))
    for face in faces:
        wires=[]
        for wire in face.Wires:
            edges=[]
            for edge in wire.Edges:
                if type(edge.Curve).__name__ not in ('Line','LineSegment'):return None
                edges.append(tuple(sorted(point(v.Point) for v in edge.Vertexes)))
            wires.append((wire.isSame(face.OuterWire),tuple(sorted(edges))))
        records.append((face.Orientation,tuple(sorted(wires))))
    return hashlib.sha256(repr(sorted(records)).encode()).hexdigest()


def valid_with_cache(shape,cache):
    fp=planar_fingerprint(shape)
    if fp is not None and fp in cache:return cache[fp], 'Reused isValid after complete translation-normalised planar topology identity at 1e-7 mm'
    good=bool(shape.isValid())
    if fp is not None:cache[fp]=good
    return good,'Native OpenCascade isValid on this actual STEP solid'


def step_check(path,expected_volume,expected_bounds,expected_solids,cache,progress=None):
    s=Part.read(str(path));b=bbox(s);solids=s.Solids
    if progress:progress(0,len(solids),None)
    validity=[]
    for index,solid in enumerate(solids,1):
        valid,method=valid_with_cache(solid,cache);validity.append({'valid':valid,'method':method})
        if progress:progress(index,len(solids),validity[-1])
    volume=s.Volume;vb=abs(volume-expected_volume);bt=max(abs(a-b) for a,b in zip(b,expected_bounds))
    vt=max(1e-4,abs(expected_volume)*1e-6)
    ok=not s.isNull() and len(solids)==expected_solids and all(x['valid'] for x in validity) and vb<=vt and bt<=.001
    return {'file':str(path),'status':'PASS' if ok else 'FAIL','sha256':sha(path),'solids':len(solids),'expected_solids':expected_solids,
            'volume_mm3':volume,'volume_delta_mm3':vb,'volume_tolerance_mm3':vt,'bounds_mm':b,'maximum_bound_delta_mm':bt,
            'bound_tolerance_mm':.001,'solid_validity':validity}


def read_3mf(path,expected,source_meshes,envelope=None,border=0,gap=0,front_band=0):
    """Stream resource meshes once, then verify every repeated build instance."""
    issues=[];objects=[];tags=lambda n:'{'+NS['m']+'}'+n
    expected_resources={}
    for exp in expected:
        oid=str(exp['objectid'])
        if oid in expected_resources:
            old=expected_resources[oid]
            if any(old[k]!=exp[k] for k in ['source_id','vertices','faces','topology_sha256']):issues.append('Conflicting expected repeated resource '+oid)
        else:expected_resources[oid]=exp
    resources={};builds=[];stack=[];current=None
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:issues.append('ZIP CRC failure')
        required={'[Content_Types].xml','_rels/.rels','3D/3dmodel.model'}
        if set(z.namelist())!=required:issues.append('Unexpected/missing OPC members; expected geometry-only package')
        for n in required:
            if n not in z.namelist():raise ValueError('Missing 3MF member '+n)
        for n in ['[Content_Types].xml','_rels/.rels']:ET.fromstring(z.read(n))
        with z.open('3D/3dmodel.model') as stream:
            for event,element in ET.iterparse(stream,events=('start','end')):
                tag=element.tag
                if event=='start':
                    stack.append(element)
                    if len(stack)==1:
                        if tag!=tags('model') or element.get('unit')!='millimeter':issues.append('Invalid root or model units')
                    elif tag==tags('object'):
                        oid=element.get('id');exp=expected_resources.get(oid)
                        if exp is None:issues.append('Unexpected resource '+str(oid))
                        h=hashlib.sha256();h.update(struct.pack('<QQ',exp['vertices'] if exp else 0,exp['faces'] if exp else 0))
                        current={'id':oid,'name':element.get('name'),'expected':exp,'hash':h,'vertices':0,'faces':0,
                                 'minimum':[float('inf')]*3,'maximum':[-float('inf')]*3,'indices_valid':True,'finite':True}
                    continue
                if tag==tags('vertex') and current is not None:
                    point=[float(element.get(a)) for a in ['x','y','z']]
                    current['hash'].update(struct.pack('<ddd',*point));current['vertices']+=1
                    for ax,value in enumerate(point):
                        current['minimum'][ax]=min(current['minimum'][ax],value);current['maximum'][ax]=max(current['maximum'][ax],value)
                    current['finite'] &= all(math.isfinite(q) for q in point)
                elif tag==tags('triangle') and current is not None:
                    face=[int(element.get(a)) for a in ['v1','v2','v3']]
                    current['indices_valid'] &= all(0<=q<current['vertices'] for q in face)
                    if min(face)>=0:current['hash'].update(struct.pack('<QQQ',*face))
                    current['faces']+=1
                elif tag==tags('object') and current is not None:
                    exp=current['expected'];oid=current['id'];digest=current['hash'].hexdigest()
                    if exp is not None:
                        source=source_meshes[exp['source_id']]
                        same=digest==source['digest']==exp['topology_sha256']
                        if not same:issues.append('Vertex/face identity differs for resource '+str(oid))
                        if current['vertices']!=exp['vertices'] or current['faces']!=exp['faces']:issues.append('Resource vertex/face count mismatch '+str(oid))
                        if current['name']!=exp.get('resource_name',exp['source_id']):issues.append('Resource definition name mismatch '+str(oid))
                        if not current['finite'] or not current['indices_valid']:issues.append('Invalid resource mesh coordinates or indices '+str(oid))
                        if oid in resources:issues.append('Duplicate resource id '+str(oid))
                        resources[oid]={'objectid':oid,'resource_name':current['name'],'source_id':exp['source_id'],
                            'vertices':current['vertices'],'triangles':current['faces'],'exact_saved_STL_vertex_face_identity':same,
                            'topology_sha256':digest,'bounds_mm':current['minimum']+current['maximum']}
                    current=None
                elif tag==tags('item') and len(stack)>=2 and stack[-2].tag==tags('build'):
                    builds.append(dict(element.attrib))
                if len(stack)>1:stack[-2].remove(element)
                stack.pop()
    if len(resources)!=len(expected_resources):issues.append('3MF distinct resource count mismatch')
    if len(builds)!=len(expected):issues.append('3MF build instance count mismatch')
    placements=[]
    for index,(item,exp) in enumerate(zip(builds,expected),1):
        oid=item.get('objectid');resource=resources.get(oid)
        if oid!=str(exp['objectid']) or exp.get('build_index',index)!=index:issues.append('Build resource/index mismatch '+str(index))
        if resource is None:issues.append('Missing resource for build '+str(index));continue
        trans=[float(x) for x in item.get('transform','1 0 0 0 1 0 0 0 1 0 0 0').split()]
        if len(trans)!=12 or trans[:9]!=[1,0,0,0,1,0,0,0,1]:issues.append('Unexpected placement matrix '+str(index));continue
        if max(abs(a-b) for a,b in zip(trans[9:],exp['translation_mm']))>1e-9:issues.append('Placement mismatch '+str(index))
        b=[q+trans[9+i%3] for i,q in enumerate(resource['bounds_mm'])];placements.append((index,b))
        if envelope:
            for ax in range(3):
                lower=(max(border,front_band) if ax==1 else border) if ax<2 else 0
                upper=envelope[ax]-border
                if b[ax]<lower-1e-5 or b[ax+3]>upper+1e-5:issues.append('Envelope violation build '+str(index))
        objects.append(dict(resource,build_index=index,name=exp['name'],placed_bounds_mm=b))
    if envelope:
        for i,(aid,a) in enumerate(placements):
            for bid,b in placements[i+1:]:
                sep=max(b[0]-a[3],a[0]-b[3],b[1]-a[4],a[1]-b[4])
                if sep<gap-1e-5:issues.append('Less than required XY gap: '+str(aid)+'/'+str(bid))
    return {'file':str(path),'sha256':sha(path),'status':'PASS' if not issues else 'FAIL','issues':issues,'objects':objects,
            'resource_count':len(resources),'build_instance_count':len(builds),
            'scope':'Independent streaming ZIP/OPC/XML, one resource per definition, exact indexed vertex/face identity with actual saved STL and every declared build placement; not vendor slicer import.'}


CHECKPOINT_SCHEMA='BBA-R01-export-readback-staged-1'


def atomic_json(path,data):
    """A completed checkpoint is never replaced by a partially written JSON."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.tmp-'+str(os.getpid()))
    with temporary.open('w') as f:
        json.dump(data,f,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(temporary,path)


def environment(root):
    root=Path(root).resolve();mf=root/'records/export_manifest.json';m=json.loads(mf.read_text())
    master=root/m['native_file'];native_hash=sha(master)
    if native_hash!=m['native_sha256_before'] or native_hash!=m['native_sha256_after']:
        raise ValueError('Saved native master changed after exports; re-export before checking')
    signature={'schema':CHECKPOINT_SCHEMA,'native_sha256':native_hash,'export_manifest_sha256':sha(mf),
               'verifier_sha256':sha(__file__),'runtime':list(App.Version())}
    return root,m,master,signature


def checkpoint_path(root,stage):return root/'records/export_checkpoints'/f'{stage}.json'


def checkpoint(root,stage,signature,resume=True):
    path=checkpoint_path(root,stage)
    if resume and path.exists():
        saved=json.loads(path.read_text())
        if saved.get('signature')==signature:return saved
        print('IGNORED_STALE_CHECKPOINT',stage,flush=True)
    return {'stage':stage,'signature':signature,'status':'NOT RUN','complete':False,'results':{},
            'scope':'Only completed actual-file checks are resumable. Stdout alone is never acceptance evidence.',
            'seconds':0.0}


def save_checkpoint(root,cp,start):
    cp['current_run_seconds']=time.time()-start
    cp['peak_process_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    atomic_json(checkpoint_path(root,cp['stage']),cp)


def file_matches(root,row):
    return bool(row and row.get('file') and (root/row['file']).exists() and sha(root/row['file'])==row.get('sha256'))


def source_target_check(c,document):
    """Re-establish the manifest's native-derived STEP/assembly targets."""
    obj=document.getObject(c['object_name']);shape=Part.getShape(obj);bounds=bbox(shape)
    rows=[];failures=[]
    volume_delta=abs(shape.Volume-c['source_volume_mm3'])
    bound_delta=max(abs(a-b) for a,b in zip(bounds,c['source_bounds_mm']))
    if volume_delta>max(1e-5,abs(shape.Volume)*1e-9) or bound_delta>1e-6 or len(shape.Solids)!=c['expected_solids']:
        failures.append('Definition targets differ from actual native shape')
    for occ in c.get('assembled_occurrences',[]):
        link=document.getObject(occ['name']);actual=Part.getShape(link);b=bbox(actual)
        vd=abs(actual.Volume-occ['volume_mm3']);bd=max(abs(a-b) for a,b in zip(b,occ['bounds_mm']))
        good=vd<=max(1e-5,abs(actual.Volume)*1e-9) and bd<=1e-6 and len(actual.Solids)==occ['solids']
        rows.append({'name':occ['name'],'status':'PASS' if good else 'FAIL','volume_difference_mm3':vd,'maximum_bound_difference_mm':bd})
        if not good:failures.append('Assembled target differs: '+occ['name'])
    return {'status':'PASS' if not failures else 'FAIL','source_volume_difference_mm3':volume_delta,
            'source_maximum_bound_difference_mm':bound_delta,'assembled_occurrences':rows,'failures':failures}


def verify_parts(root,resume=True):
    root,m,master,signature=environment(root);start=time.time();cp=checkpoint(root,'parts',signature,resume)
    cp['complete']=False;cp['status']='NOT RUN';save_checkpoint(root,cp,start)
    cache={};document=App.openDocument(str(master));document.recompute()
    try:
        for c in m['parts']:
            old=cp['results'].get(c['id'])
            if old and old.get('status')=='PASS' and file_matches(root,old.get('step')) and (not c.get('stl') or file_matches(root,old.get('mesh'))):
                print('RESUMED_ACTUAL_CHECK',c['id'],flush=True);continue
            targets=source_target_check(c,document)
            obj=document.getObject(c['object_name']);s=Part.getShape(obj)
            sc=step_check(root/c['step'],s.Volume,bbox(s),len(s.Solids),cache);sc['file']=c['step']
            sc['generation_hash_matches']=sc['sha256']==c['step_sha256']
            if not sc['generation_hash_matches']:sc['status']='FAIL'
            row={'step':sc,'native_targets':targets};top=None
            if c.get('stl'):
                path=root/c['stl'];mesh=Mesh.Mesh(str(path));top=mesh_topology(mesh)
                expected=c['print_volume_mm3'];dv=abs(top.get('signed_volume_mm3',0)-expected);relative=dv/max(abs(expected),1e-12)
                db=max(abs(a-b) for a,b in zip(top.get('bounds_mm',[0]*6),c['print_bounds_mm']))
                top.update(file=c['stl'],sha256=sha(path),source_volume_mm3=expected,absolute_volume_delta_mm3=dv,
                           relative_volume_delta=relative,relative_volume_tolerance=.005,maximum_bound_delta_mm=db,
                           bound_tolerance_mm=c['meshing']['linear_mm']+5e-5,expected_components=c['expected_solids'])
                top['generation_hash_matches']=top['sha256']==c['stl_sha256']
                if (top.get('edge_connected_components')!=c['expected_solids'] or relative>.005
                    or db>c['meshing']['linear_mm']+5e-5 or top.get('topology_sha256')!=c['mesh_topology_sha256']
                    or not top['generation_hash_matches']):top['status']='FAIL'
                row['mesh']=top;del mesh
            row['status']='PASS' if sc['status']=='PASS' and targets['status']=='PASS' and (top is None or top['status']=='PASS') else 'FAIL'
            cp['results'][c['id']]=row;save_checkpoint(root,cp,start)
            print('VERIFIED_AND_CHECKPOINTED',c['id'],row['status'],flush=True)
            del s,obj;gc.collect()
    finally:
        App.closeDocument(document.Name);del document;cache.clear();gc.collect()
    cp['native_unchanged']=sha(master)==signature['native_sha256']
    cp['complete']=set(cp['results'])=={c['id'] for c in m['parts']}
    cp['status']='PASS' if cp['complete'] and cp['native_unchanged'] and all(r['status']=='PASS' for r in cp['results'].values()) else 'FAIL'
    cp['seconds']+=time.time()-start;save_checkpoint(root,cp,start);return cp


def require_parts(root,m,signature):
    path=checkpoint_path(root,'parts')
    if not path.exists():raise ValueError('Run the parts stage first; no saved actual-check checkpoint exists')
    cp=json.loads(path.read_text())
    if cp.get('signature')!=signature or not cp.get('complete') or cp.get('status')!='PASS':
        raise ValueError('Parts checkpoint is incomplete, failed or bound to different inputs')
    for c in m['parts']:
        row=cp['results'].get(c['id'],{})
        if not file_matches(root,row.get('step')) or (c.get('stl') and not file_matches(root,row.get('mesh'))):
            raise ValueError('A checked STEP/STL changed after its saved check: '+c['id'])
    return cp


def verify_assembly(root,resume=True):
    # This stage deliberately does NOT open the native document. The parts
    # checkpoint has freshly measured every source and assembled target.
    root,m,master,signature=environment(root);start=time.time();require_parts(root,m,signature)
    cp=checkpoint(root,'assembly',signature,resume);a=m.get('assembly')
    old=cp['results'].get('assembly')
    if cp.get('complete') and cp.get('status')=='PASS' and (not a or file_matches(root,old)):
        print('RESUMED_ACTUAL_ASSEMBLY_CHECK',flush=True);return cp
    cp['complete']=False;cp['status']='NOT RUN';cp['solid_progress']=[];save_checkpoint(root,cp,start)
    if a:
        boxes=[r['bounds_mm'] for r in a['occurrences']]
        expected=[min(b[i] for b in boxes) for i in range(3)]+[max(b[i] for b in boxes) for i in range(3,6)]
        # Exact occurrence records must also agree with the component records
        # which were checked against the native document in the parts stage.
        flat=[r for c in m['parts'] for r in c.get('assembled_occurrences',[])]
        if flat!=a['occurrences']:raise ValueError('Assembly targets differ from the validated component occurrence list')
        if abs(sum(r['volume_mm3'] for r in flat)-a['expected_volume_mm3'])>1e-6 or sum(r['solids'] for r in flat)!=a['expected_solids']:
            raise ValueError('Assembly native-derived total targets are inconsistent')
        def progress(index,total,result):
            cp['readback_solids']=total
            if result is not None:cp['solid_progress'].append(dict(result,index=index))
            save_checkpoint(root,cp,start)
            if index==0 or index%5==0 or index==total:print('ASSEMBLY_SOLID_PROGRESS',index,total,flush=True)
        sc=step_check(root/a['file'],a['expected_volume_mm3'],expected,a['expected_solids'],{},progress)
        sc['file']=a['file'];sc['generation_hash_matches']=sc['sha256']==a['sha256']
        if not sc['generation_hash_matches']:sc['status']='FAIL'
        cp['results']['assembly']=sc
    cp['native_unchanged']=sha(master)==signature['native_sha256'];cp['complete']=True
    cp['status']='PASS' if cp['native_unchanged'] and all(r['status']=='PASS' for r in cp['results'].values()) else 'FAIL'
    cp['seconds']+=time.time()-start;save_checkpoint(root,cp,start);return cp


def verify_3mf(root,resume=True):
    # Meshes are streamed from ZIP/XML; no native document or assembly STEP is
    # resident in this stage. Saved actual STL topology digests are hash-bound.
    root,m,master,signature=environment(root);start=time.time();parts=require_parts(root,m,signature)
    cp=checkpoint(root,'three_mf',signature,resume);cp['complete']=False;cp['status']='NOT RUN';save_checkpoint(root,cp,start)
    source_meshes={c['id']:{'digest':parts['results'][c['id']]['mesh']['topology_sha256'],
                          'quantity':c['print_quantity'],'process':c['process'].upper()}
                   for c in m['parts'] if c.get('stl')}
    desired=[]
    for c in m['parts']:
        if not c.get('three_mf'):continue
        desired.append(c['three_mf']);old=cp['results'].get(c['three_mf'])
        if old and old['status']=='PASS' and file_matches(root,old):continue
        check=read_3mf(root/c['three_mf'],c['three_mf_objects'],source_meshes);check['file']=c['three_mf']
        check['generation_hash_matches']=check['sha256']==c['three_mf_sha256']
        if not check['generation_hash_matches']:check['status']='FAIL'
        cp['results'][c['three_mf']]=check;save_checkpoint(root,cp,start)
        print('VERIFIED_3MF',c['id'],check['status'],flush=True)
    quantities=collections.Counter()
    for layout in m['layouts']:
        desired.append(layout['file']);check=cp['results'].get(layout['file'])
        if not (check and check['status']=='PASS' and file_matches(root,check)):
            check=read_3mf(root/layout['file'],layout['objects'],source_meshes,layout['envelope_mm'],layout['border_mm'],layout['placement_gap_mm'],layout.get('front_reserved_band_mm',0))
            check['file']=layout['file'];check['generation_hash_matches']=check['sha256']==layout['sha256']
            if not check['generation_hash_matches']:check['status']='FAIL'
            cp['results'][layout['file']]=check;save_checkpoint(root,cp,start)
            print('VERIFIED_3MF_LAYOUT',layout['file'],check['status'],flush=True)
        quantities.update(o['source_id'] for o in check['objects'])
    cp['quantity_checks']=[{'id':name,'required':info['quantity'],'in_layouts':quantities[name],
                           'status':'PASS' if quantities[name]==info['quantity'] else 'FAIL'} for name,info in source_meshes.items()]
    cp['native_unchanged']=sha(master)==signature['native_sha256'];cp['complete']=set(cp['results'])==set(desired)
    cp['status']='PASS' if cp['complete'] and cp['native_unchanged'] and all(r['status']=='PASS' for r in cp['results'].values()) and all(r['status']=='PASS' for r in cp['quantity_checks']) else 'FAIL'
    cp['seconds']+=time.time()-start;save_checkpoint(root,cp,start);return cp


def combine(root):
    root,m,master,signature=environment(root);parts=require_parts(root,m,signature);stages={'parts':parts}
    for stage in ['assembly','three_mf']:
        path=checkpoint_path(root,stage)
        if not path.exists():raise ValueError('Missing actual stage record: '+stage)
        cp=json.loads(path.read_text())
        if cp.get('signature')!=signature or not cp.get('complete'):raise ValueError('Incomplete or stale stage: '+stage)
        for row in cp['results'].values():
            if not file_matches(root,row):raise ValueError('Checked delivered file changed: '+row.get('file','?'))
        stages[stage]=cp
    report={'project':'BR_BBA_R01','runtime':App.Version(),'native_sha256':signature['native_sha256'],
        'export_manifest_sha256':signature['export_manifest_sha256'],'verifier_sha256':signature['verifier_sha256'],
        'scope':'Actual delivered digital exports; independent resumable stages. Physical printing, assembly, paint and running NOT RUN.',
        'step_checks':[parts['results'][c['id']]['step'] for c in m['parts']],
        'mesh_checks':[parts['results'][c['id']]['mesh'] for c in m['parts'] if c.get('stl')],
        'native_target_checks':[dict(parts['results'][c['id']]['native_targets'],id=c['id']) for c in m['parts']],
        'three_mf_checks':list(stages['three_mf']['results'].values()),'quantity_checks':stages['three_mf']['quantity_checks'],
        'failures':[],'stages':{name:{'file':str(checkpoint_path(root,name).relative_to(root)),'sha256':sha(checkpoint_path(root,name)),
                    'status':cp['status'],'seconds':cp['seconds'],'peak_process_rss_kib':cp.get('peak_process_rss_kib')} for name,cp in stages.items()}}
    if m.get('assembly'):report['step_checks'].append(stages['assembly']['results']['assembly'])
    for key in ['step_checks','mesh_checks','native_target_checks','three_mf_checks','quantity_checks']:
        report['failures'] += [key+': '+r.get('file',r.get('id','?')) for r in report[key] if r['status']!='PASS']
    report['native_unchanged']=all(cp.get('native_unchanged') for cp in stages.values()) and sha(master)==signature['native_sha256']
    if not report['native_unchanged']:report['failures'].append('Native master changed during verification')
    gp=root/'records/export_generation_report.json'
    if gp.exists():
        gen=json.loads(gp.read_text());report['console_warnings']=gen.get('console_warnings',[])
        if report['console_warnings']:
            resolution=root/'records/export_warning_resolution.json';good=False
            if resolution.exists():
                r=json.loads(resolution.read_text());good=r.get('status')=='PASS' and r.get('console_sha256')==sha(root/gen['console_log']);report['warning_resolution']=r
            if not good:report['failures'].append('Unresolved exporter console warnings')
    else:report['failures'].append('Missing exporter console/warning record')
    report['seconds']=sum(cp['seconds'] for cp in stages.values());report['status']='PASS' if not report['failures'] else 'FAIL'
    report['physical_trials']='NOT RUN';report['vendor_slicer_import']='NOT RUN'
    report['memory_control']='Parts (native resident), assembly STEP (no native document) and streamed 3MF run in separate processes. Atomic hash-bound checkpoints retain completed actual checks.'
    atomic_json(root/'records/export_verification.json',report);return report


def verify_project(root,resume=True):
    # A new process per stage guarantees that OpenCascade/native caches from
    # hundreds of intermediate features cannot accumulate with the full STEP.
    for stage in ['parts','assembly','3mf']:
        command=[sys.executable,str(Path(__file__).resolve()),'--root',str(Path(root).resolve()),'--stage',stage]
        if not resume:command.append('--no-resume')
        subprocess.run(command,check=True)
    return combine(root)


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT)
    ap.add_argument('--stage',choices=['all','parts','assembly','3mf','combine'],default='all')
    ap.add_argument('--no-resume',action='store_true',help='Rerun actual checks instead of using exact hash-bound completed checkpoints')
    a=ap.parse_args()
    fn={'parts':verify_parts,'assembly':verify_assembly,'3mf':verify_3mf,'combine':combine,'all':verify_project}[a.stage]
    r=fn(a.root) if a.stage=='combine' else fn(a.root,resume=not a.no_resume)
    print(json.dumps({'stage':a.stage,'status':r['status'],'failures':r.get('failures',[]),'seconds':r.get('seconds')},indent=2))
    if r['status']!='PASS':raise SystemExit(2)

