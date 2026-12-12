"""Export the saved BBA native master without modifying it.

Inputs: BR_BBA_R01.FCStd and records/component_manifest.json (a list, or a
mapping with 'parts'). Each row requires id, object_name, process; optional
reference, coupon, quantity, instances, print_rotation_axis_angle and meshing.
Instances are {name: saved App::Link name, role: assembled/exploded/...}.

Outputs retain original rail datums in STEP and assembly STL. Print STL and
3MF use candidate rigid orientations and model millimetres. Plate layouts are
separated geometry only; supports, exposure/layer settings and slicing are NOT
RUN. No mesh repair, shape healing or native-model save is performed.
"""
from pathlib import Path
import os,sys,json,math,time,hashlib,zipfile,struct,re,contextlib
import xml.etree.ElementTree as ET
os.environ.setdefault('UCX_VFS_ENABLE','n')
for _p in ['/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib']:
    if _p not in sys.path:sys.path.append(_p)
import FreeCAD as App,Part,Mesh,MeshPart
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def bounds(shape):
    b=shape.optimalBoundingBox(False,False)
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def safe(name):
    x=re.sub(r'[^A-Za-z0-9_.-]+','_',str(name))
    if not x or x in ('.','..'):raise ValueError('Invalid component id')
    return x

def mesh_shape(s,linear,degrees):
    # cleaned() discards cached triangulation only; native surfaces unchanged.
    return MeshPart.meshFromShape(Shape=s.cleaned(),LinearDeflection=linear,
                                 AngularDeflection=math.radians(degrees),Relative=False)

def topology_digest(mesh):
    v,f=mesh.Topology;h=hashlib.sha256()
    h.update(struct.pack('<QQ',len(v),len(f)))
    for p in v:h.update(struct.pack('<ddd',float(p.x),float(p.y),float(p.z)))
    for t in f:h.update(struct.pack('<QQQ',*t))
    return h.hexdigest()

def orientation_steps(c,shape):
    if 'print_rotation_axis_angle' in c:
        value=c['print_rotation_axis_angle'];return [value] if value else []
    name=c['id'].lower()
    if name.startswith('uf01_'):return [[1,0,0,180]]
    if 'bearingcarrier' in name or ('wheelset_fixture' in name and 'carrier' in name):
        # L cup opening normal is +Y; R is -Y. Aim each opening upwards.
        return [[1,0,0,90 if '_l_' in name else -90]]
    if name=='coupon_bearing_seat_matrix':return [[1,0,0,-90]]
    if c['process'].upper()=='FDM':return []
    if c.get('coupon'):return []
    if 'deck_comb' in name:return [[1,0,0,25]]
    if name.startswith('uf02_solebar_'):
        side=-1 if '_l' in name else 1
        return [[1,0,0,side*90],[1,0,0,side*25]]
    if name.startswith('en01_end_frame_'):
        return [[0,1,0,90 if name.endswith('_a') else -90],[1,0,0,25]]
    if 'sideframe' in name:return [[1,0,0,-90 if '_l_' in name else 90]]
    if shape.BoundBox.XLength>150:return [[0,1,0,35]]
    return []

def combined_axis_angle(steps):
    if not steps:return None
    rotation=App.Rotation()
    for axis in steps:rotation=App.Rotation(App.Vector(*axis[:3]),axis[3]).multiply(rotation)
    ax=rotation.Axis
    return [ax.x,ax.y,ax.z,math.degrees(rotation.Angle)]

def mesh_settings(c):
    m=c.get('meshing') or {}
    finer='coil' in c['id'].lower()
    return float(m.get('linear_mm',.005 if finer else .01)),float(m.get('angular_degrees',5))

def write_3mf(path,items):
    """Stream one resource per source definition and one build item per copy.

    items: [{name, mesh, translation:[x,y,z], source_id}]. Repeated quantities
    reuse their actual definition resource. Streamed XML avoids retaining an
    additional multi-million-element tree for detailed wagon plate layouts.
    """
    from xml.sax.saxutils import escape,quoteattr
    resources={};inventory=[]
    for item in items:
        sid=item['source_id']
        if sid not in resources:resources[sid]={'id':len(resources)+1,'mesh':item['mesh']}
    ct=b'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rel=b'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml',ct);z.writestr('_rels/.rels',rel)
        with z.open('3D/3dmodel.model','w',force_zip64=True) as stream:
            def write(value):stream.write(value.encode('utf-8'))
            def chunks(lines):
                batch=[]
                for line in lines:
                    batch.append(line)
                    if len(batch)==10000:write(''.join(batch));batch=[]
                if batch:write(''.join(batch))
            write('<?xml version="1.0" encoding="UTF-8"?><model xmlns="'+NS+'" unit="millimeter" xml:lang="en-GB">')
            write('<metadata name="Title">'+escape(path.stem)+'</metadata>')
            write('<metadata name="Description">Geometry only. Candidate orientation; no supports, material, exposure, layers or printer instructions.</metadata><resources>')
            for sid,resource in resources.items():
                vertices,faces=resource['mesh'].Topology
                resource.update(vertices=len(vertices),faces=len(faces),topology_sha256=topology_digest(resource['mesh']))
                write('<object id="%d" type="model" name=%s><mesh><vertices>'%(resource['id'],quoteattr(sid)))
                chunks('<vertex x="%s" y="%s" z="%s"/>'%(repr(float(v.x)),repr(float(v.y)),repr(float(v.z))) for v in vertices)
                write('</vertices><triangles>')
                chunks('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(t) for t in faces)
                write('</triangles></mesh></object>')
            write('</resources><build>')
            for i,item in enumerate(items,1):
                resource=resources[item['source_id']];off=item.get('translation',[0,0,0])
                write('<item objectid="%d" transform="1 0 0 0 1 0 0 0 1 %s"/>'%(resource['id'],' '.join(repr(float(q)) for q in off)))
                inventory.append({'objectid':resource['id'],'build_index':i,'name':item['name'],
                                  'resource_name':item['source_id'],'source_id':item['source_id'],
                                  'translation_mm':off,'vertices':resource['vertices'],'faces':resource['faces'],
                                  'topology_sha256':resource['topology_sha256']})
            write('</build></model>')
    return inventory


def export_step_occurrences(path,occurrences):
    # Stock headless Part.export can omit App::Link objects. Evaluated shapes
    # in this temporary export document preserve every occurrence; the editable
    # master and its original links are not replaced or saved.
    tmp=App.newDocument('BBAEvaluatedSTEP');objects=[]
    try:
        for i,(name,shape) in enumerate(occurrences):
            o=tmp.addObject('Part::Feature','Occurrence_'+str(i));o.Label=name;o.Shape=shape;objects.append(o)
        tmp.recompute();Part.export(objects,str(path))
    finally:App.closeDocument(tmp.Name)


def pack_layouts(root,process,items):
    envelope=[200.,125.,235.] if process=='RESIN' else [256.,256.,256.]
    border=5.;gap=5.;start_y=30. if process=='FDM' else border;plates=[];plate=[];x=border;y=start_y;row_depth=0
    for item in sorted(items,key=lambda a:(-a['size'][1],-a['size'][0],a['name'])):
        w,h,z=item['size'];base_z=5. if process=='RESIN' else 0.
        if w>envelope[0]-2*border+1e-6 or h>envelope[1]-border-start_y+1e-6 or z+base_z>envelope[2]-border+1e-6:
            raise ValueError('Oriented component exceeds reserved '+process+' envelope: '+item['name']+' '+str(item['size']))
        if x+w>envelope[0]-border+1e-6:x=border;y+=row_depth+gap;row_depth=0
        if y+h>envelope[1]-border+1e-6:
            plates.append(plate);plate=[];x=border;y=start_y;row_depth=0
        item=dict(item);item['translation']=[x,y,base_z];plate.append(item);x+=w+gap;row_depth=max(row_depth,h)
    if plate:plates.append(plate)
    records=[]
    for i,plate in enumerate(plates,1):
        path=root/'exports/3mf_layouts'/('%s_geometry_plate_%02d.3mf'%(process.lower(),i))
        inventory=write_3mf(path,plate)
        records.append({'file':str(path.relative_to(root)),'sha256':sha(path),'process':process,
                        'envelope_mm':envelope,'border_mm':border,'placement_gap_mm':gap,'front_reserved_band_mm':30. if process=='FDM' else 0.,
                        'base_z_mm':5. if process=='RESIN' else 0.,'objects':inventory,
                        'scope':'Bounding-box geometric layout; physical supports, drainage, islands, layer preview and slicing NOT RUN.'})
    return records


def export_project(root,selected_ids=None):
    root=Path(root).resolve();start=time.time();mf=root/'records/component_manifest.json'
    source=json.loads(mf.read_text());components=source['parts'] if isinstance(source,dict) else source
    if selected_ids:components=[c for c in components if c['id'] in selected_ids]
    if not components:raise ValueError('No components selected')
    if len({safe(c['id']) for c in components})!=len(components):raise ValueError('Component filenames would collide')
    master=root/'BR_BBA_R01.FCStd';before=sha(master);d=App.openDocument(str(master))
    # Export saved, already-verified geometry. Do not gratuitously force every
    # expensive deck Boolean to recompute during export.
    for folder in ['step_parts','resin','fdm','assembly_meshes','3mf_parts','3mf_layouts']:(root/'exports'/folder).mkdir(parents=True,exist_ok=True)
    records=[];plates={'RESIN':[],'FDM':[]};assembled=[];assembly_inventory=[];native_valid_cache={}
    try:
        for c in components:
            c=dict(c);name=safe(c['id']);o=d.getObject(c['object_name'])
            if o is None:raise ValueError('Missing saved definition '+c['object_name'])
            s=Part.getShape(o);master_obj=o.getLinkedObject(True) if o.TypeId=='App::Link' else o
            if s.isNull():raise ValueError('Null saved definition '+c['id'])
            if master_obj.Name not in native_valid_cache:native_valid_cache[master_obj.Name]=master_obj.Shape.isValid()
            if not native_valid_cache[master_obj.Name]:raise ValueError('Invalid native source '+master_obj.Name)
            row={k:v for k,v in c.items() if k!='object'}
            row.update(native_master=master_obj.Name,native_source_valid=True,source_bounds_mm=bounds(s),
                       source_volume_mm3=s.Volume,expected_solids=len(s.Solids))
            step=root/'exports/step_parts'/(name+'.step');s.exportStep(str(step))
            row.update(step=str(step.relative_to(root)),step_sha256=sha(step))
            lin,ang=mesh_settings(c);row['meshing']={'linear_mm':lin,'angular_degrees':ang,'relative':False}
            # Store the definition at its source datum for exact render reuse.
            am=root/'exports/assembly_meshes'/(name+'.stl');mesh_shape(s,lin,ang).write(str(am))
            row['assembly_stl']=str(am.relative_to(root));row['assembly_stl_sha256']=sha(am)
            instances=[v for v in c.get('instances',[]) if v.get('role')=='assembled']
            if not instances and not c.get('coupon'):instances=[{'name':o.Name,'role':'assembled','fallback_definition':True}]
            row['assembled_occurrences']=[]
            for inst in instances:
                if c.get('coupon'):continue
                obj=d.getObject(inst['name'])
                if obj is None:raise ValueError('Missing assembled instance '+inst['name'])
                shape=Part.getShape(obj);assembled.append((inst['name'],shape))
                info={'name':inst['name'],'source_id':c['id'],'bounds_mm':bounds(shape),'volume_mm3':shape.Volume,'solids':len(shape.Solids)}
                row['assembled_occurrences'].append(info);assembly_inventory.append(info)
            qty=int(c.get('quantity') or max(1,len(instances)))
            if qty<1:raise ValueError('Non-positive component quantity')
            row['print_quantity']=qty if not c.get('reference') and c['process'].upper() in plates else 0
            if row['print_quantity']:
                local=s.copy();steps=orientation_steps(c,s);rot=combined_axis_angle(steps)
                for step in steps:local.rotate(App.Vector(),App.Vector(*step[:3]),float(step[3]))
                b=bounds(local);shift=[-b[0],-b[1],-b[2]];local.translate(App.Vector(*shift))
                pb=bounds(local);mesh=mesh_shape(local,lin,ang)
                stl=root/'exports'/c['process'].lower()/(name+'.stl');mesh.write(str(stl))
                # 3MF is built from the actual saved STL readback, so precision
                # and indexed topology can be checked exactly against delivery.
                decoded=Mesh.Mesh(str(stl));vertices,faces=decoded.Topology
                row.update(stl=str(stl.relative_to(root)),stl_sha256=sha(stl),vertices=len(vertices),triangles=len(faces),
                           mesh_topology_sha256=topology_digest(decoded),print_rotation_axis_angle=rot,print_rotation_steps=steps,
                           print_translation_mm=shift,print_bounds_mm=pb,print_volume_mm3=local.Volume,
                           orientation_status='Candidate geometric orientation; supports and slicing NOT RUN')
                part3mf=root/'exports/3mf_parts'/(name+'.3mf')
                inventory=write_3mf(part3mf,[{'name':c['id'],'source_id':c['id'],'mesh':decoded,'translation':[0,0,0]}])
                row.update(three_mf=str(part3mf.relative_to(root)),three_mf_sha256=sha(part3mf),three_mf_objects=inventory)
                for n in range(qty):
                    plates[c['process'].upper()].append({'name':c['id']+'__copy_%02d'%(n+1),'source_id':c['id'],'mesh':decoded,
                                                        'size':[pb[3]-pb[0],pb[4]-pb[1],pb[5]-pb[2]]})
            else:row['export_scope']='Bought/wire reference; no print STL or printer-layout placement'
            records.append(row);print('EXPORTED',c['id'],row.get('triangles','reference'),flush=True)
        assembly=root/'exports/BR_BBA_R01_Assembly.step'
        if assembled:export_step_occurrences(assembly,assembled)
        layouts=[]
        for proc,items in plates.items():layouts.extend(pack_layouts(root,proc,items))
        record={'project':'BR_BBA_R01','runtime':App.Version(),'native_file':str(master.relative_to(root)),
                'native_sha256_before':before,'source_component_manifest_sha256':sha(mf),'parts':records,
                'assembly':{'file':str(assembly.relative_to(root)),'sha256':sha(assembly),'occurrences':assembly_inventory,
                            'expected_solids':sum(r['solids'] for r in assembly_inventory),'expected_volume_mm3':sum(r['volume_mm3'] for r in assembly_inventory)} if assembled else None,
                'layouts':layouts,'seconds':time.time()-start,'scope':'Export generation only; independent actual-file readback is verify_exports.py. Geometry-only 3MF is not a prepared slicer job.'}
    finally:App.closeDocument(d.Name)
    record['native_sha256_after']=sha(master);record['native_unchanged']=record['native_sha256_after']==before
    if not record['native_unchanged']:raise RuntimeError('Export altered the native master')
    (root/'records/export_manifest.json').write_text(json.dumps(record,indent=2))
    return record


@contextlib.contextmanager
def capture_native_console(path):
    path.parent.mkdir(parents=True,exist_ok=True);sys.stdout.flush();sys.stderr.flush()
    save_out=os.dup(1);save_err=os.dup(2)
    with path.open('w') as stream:
        try:
            os.dup2(stream.fileno(),1);os.dup2(stream.fileno(),2);yield
        finally:
            sys.stdout.flush();sys.stderr.flush();os.dup2(save_out,1);os.dup2(save_err,2);os.close(save_out);os.close(save_err)


def main():
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT);ap.add_argument('--ids',help='Comma-separated ids; use an isolated test project, not a partial final release')
    a=ap.parse_args();root=a.root.resolve();log=root/'records/export_console.log'
    with capture_native_console(log):record=export_project(root,set(a.ids.split(',')) if a.ids else None)
    lines=log.read_text(errors='replace').splitlines();warnings=[s for s in lines if re.search(r'warning|error|failed|exception',s,re.I)]
    summary={'native_unchanged':record['native_unchanged'],'parts':len(record['parts']),'layouts':len(record['layouts']),
             'console_warnings':warnings,'warning_review_status':'NOT APPLICABLE' if not warnings else 'REVIEW REQUIRED',
             'console_log':str(log.relative_to(root)),'seconds':record['seconds']}
    (root/'records/export_generation_report.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
