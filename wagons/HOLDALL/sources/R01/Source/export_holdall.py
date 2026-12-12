"""Export actual saved R01 component definitions, excluding display duplicates.

STL stores millimetres by project convention. STEP retains the rail datum.
3MF files explicitly declare millimetres and contain separated geometry only.
No supports, resin exposure, nozzle, layer or vendor slicer settings are claimed.
"""
from pathlib import Path
import sys,os,json,math,time,hashlib,zipfile,struct
import xml.etree.ElementTree as ET
# UCX's optional monitoring VFS tries to create a prohibited diagnostic socket
# in this runtime. Disabling that unrelated monitor resolves the warning; it
# does not change CAD, STEP or mesh generation. Actual files are read back.
os.environ.setdefault('UCX_VFS_ENABLE','n')
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App,Part,Mesh,MeshPart
ROOT=Path(__file__).resolve().parents[1]
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'

def mesh_shape(shape,linear=.01,degrees=5):
    # Remove cached display tessellation only. Native surfaces, edges and solid
    # topology are unchanged; no mesh repair or geometric healing is performed.
    return MeshPart.meshFromShape(Shape=shape.cleaned(),LinearDeflection=linear,AngularDeflection=math.radians(degrees),Relative=False)

def settings(c):
    # OCC7.8.1 creates crossing facets at this buffer's clipped spherical edge
    # with0.005mm/2deg. Fresh0.005mm/5deg retains the fine chord tolerance and
    # passes independent topology/intersection checks. See warning record.
    # The long thin round guide run needs4deg to keep decoded volume within
    # the unchanged0.5percent verification tolerance without crossing facets.
    if c['id'].startswith('SideL_Guide_Rail_'):return (.005,4)
    return (.005,5) if 'Buffer' in c['id'] else (.01,5)

def rotation(c):
    if c['id'].startswith('Hood_'):return [0,1,0,20]
    if c['id'].startswith('Fixed_End'):return [0,1,0,70]
    if 'BearingCarrier_' in c['id']:
        # Present the blind cup seats with their axes vertical/open upwards.
        # This is a candidate print orientation; mounting holes/nut recesses
        # still need layer and fit inspection in the actual X1C slicer.
        return [1,0,0,-90] if c['id'].endswith('_R') else [1,0,0,90]
    return None

def write_3mf(path,items,transforms=None):
    ET.register_namespace('',NS)
    m=ET.Element('{'+NS+'}model',unit='millimeter',attrib={'{http://www.w3.org/XML/1998/namespace}lang':'en-GB'})
    title=ET.SubElement(m,'{'+NS+'}metadata',name='Title');title.text=path.stem
    desc=ET.SubElement(m,'{'+NS+'}metadata',name='Description');desc.text='Separated geometry only; no supports or slicer process. Candidate interfaces and historical details remain qualified in the guide.'
    resources=ET.SubElement(m,'{'+NS+'}resources');build=ET.SubElement(m,'{'+NS+'}build')
    for i,(name,mesh) in enumerate(items,1):
        obj=ET.SubElement(resources,'{'+NS+'}object',id=str(i),type='model',name=name)
        me=ET.SubElement(obj,'{'+NS+'}mesh');vv=ET.SubElement(me,'{'+NS+'}vertices');tt=ET.SubElement(me,'{'+NS+'}triangles')
        vertices,facets=mesh.Topology
        for v in vertices:ET.SubElement(vv,'{'+NS+'}vertex',x=f'{v.x:.8f}',y=f'{v.y:.8f}',z=f'{v.z:.8f}')
        for t in facets:ET.SubElement(tt,'{'+NS+'}triangle',v1=str(t[0]),v2=str(t[1]),v3=str(t[2]))
        at={'objectid':str(i)}
        if transforms is not None:
            x,y,z=transforms[i-1];at['transform']=f'1 0 0 0 1 0 0 0 1 {x:.8f} {y:.8f} {z:.8f}'
        ET.SubElement(build,'{'+NS+'}item',**at)
    ct=b'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rel=b'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml',ct);z.writestr('_rels/.rels',rel);z.writestr('3D/3dmodel.model',ET.tostring(m,encoding='utf-8',xml_declaration=True))

def main(root=None,body_only=False):
    global ROOT
    if root:ROOT=Path(root).resolve()
    start=time.time();mf=ROOT/'records'/('body_manifest.json' if body_only else 'build_manifest.json')
    manifest=json.loads(mf.read_text());master=ROOT/manifest['native_file']
    sha=hashlib.sha256(master.read_bytes()).hexdigest();d=App.openDocument(str(master));d.recompute()
    for p in ['exports/assembly_meshes','exports/reference','exports/resin','exports/fdm','exports/step_parts','exports/3mf_parts','exports/3mf_layouts']:(ROOT/p).mkdir(parents=True,exist_ok=True)
    printed=[];all_parts=[];plates={'resin':[],'fdm':[]};rows=[]
    for c in manifest['parts']:
        o=d.getObject(c['object_name']);s=Part.getShape(o)
        if s.isNull() or not s.isValid() or len(s.Solids)!=1:raise ValueError('Invalid native component '+c['id'])
        lin,ang=settings(c);world_mesh=mesh_shape(s,lin,ang)
        assemblypath=ROOT/'exports/assembly_meshes'/(c['id']+'.stl');world_mesh.write(str(assemblypath))
        row=c.copy();row['assembly_stl']=str(assemblypath.relative_to(ROOT))
        row['triangles']=world_mesh.CountFacets;row['meshing']={'linear_mm':lin,'angular_degrees':ang,'relative':False}
        if not c.get('coupon'):all_parts.append(o)
        if c.get('reference'):
            row['export_scope']='Bought reference envelope, not a printable part';rows.append(row);continue
        local=s.copy();rot=rotation(c)
        if rot:local.rotate(App.Vector(),App.Vector(*rot[:3]),rot[3])
        bb=local.BoundBox;shift=[-bb.XMin,-bb.YMin,-bb.ZMin]
        local.translate(App.Vector(*shift))
        # Tessellate after the rigid presentation transform. This is still the
        # same native geometry, not a repaired or smoothed mesh.
        mesh=mesh_shape(local,lin,ang)
        proc=c['process'].lower();folder='resin' if proc=='resin' else 'fdm'
        stl=ROOT/'exports'/folder/(c['id']+'.stl');mesh.write(str(stl))
        part3mf=ROOT/'exports/3mf_parts'/(c['id']+'.3mf');write_3mf(part3mf,[(c['id'],mesh)])
        steppath=ROOT/'exports/step_parts'/(c['id']+'.step');s.exportStep(str(steppath))
        box=local.BoundBox
        row.update(stl=str(stl.relative_to(ROOT)),step=str(steppath.relative_to(ROOT)),three_mf=str(part3mf.relative_to(ROOT)),
            print_rotation_axis_angle=rot,print_translation=shift,print_bbox=[box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax],
            orientation_status='Candidate geometry orientation; supports and sliced layers NOT RUN')
        rows.append(row);plates[folder].append((c['id'],mesh,(box.XLength,box.YLength,box.ZLength),bool(c.get('coupon'))))
        if not c.get('coupon'):printed.append(o)
        print('EXPORTED',c['id'],mesh.CountFacets,flush=True)
    # The installed headless STEP writer omits App::Link entries in Part.export.
    # Export temporary standard Part::Features containing the evaluated native
    # solids. This preserves every physical occurrence without touching master
    # geometry or replacing its editable linked definitions.
    for objects,filename in [(all_parts,'Norsk_Hydro_Holdall_R01_Assembly.step'),(printed,'Norsk_Hydro_Holdall_R01_Print_Parts.step')]:
        temporary=App.newDocument('Evaluated_STEP_Export');features=[]
        for i,o in enumerate(objects):
            evaluated=Part.getShape(o)
            if len(evaluated.Solids)!=1:raise ValueError('STEP export expects one solid per component: '+o.Name)
            q=temporary.addObject('Part::Feature','Physical_'+str(i));q.Label=o.Label;q.Shape=evaluated.Solids[0];features.append(q)
        temporary.recompute();Part.export(features,str(ROOT/'exports'/filename));App.closeDocument(temporary.Name)
    layout=[]
    for process,items in plates.items():
        envelope=(200.,125.,235.) if process=='resin' else (256.,256.,256.)
        margin=10. if process=='resin' else 6.;gap=6.
        # Row packing is only an honest geometric envelope check. The reserved
        # margin is not generated support geometry or a slicer qualification.
        sets=[];current=[];trans=[];x=y=margin;rowh=0
        for name,mesh,bbox,coupon in sorted(items,key=lambda t:t[2][1],reverse=True):
            w,h,z=bbox
            if w>envelope[0]-2*margin or h>envelope[1]-2*margin or z>envelope[2]-2*margin:
                raise ValueError('Candidate oriented part exceeds reserved printer envelope: '+name)
            if x+w>envelope[0]-margin:x=margin;y+=rowh+gap;rowh=0
            if y+h>envelope[1]-margin:
                sets.append((current,trans));current=[];trans=[];x=y=margin;rowh=0
            current.append((name,mesh));trans.append((x,y,margin if process=='resin' else 0));x+=w+gap;rowh=max(rowh,h)
        if current:sets.append((current,trans))
        for i,(group,offsets) in enumerate(sets,1):
            path=ROOT/'exports/3mf_layouts'/f'{process}_geometry_layout_{i:02d}.3mf';write_3mf(path,group,offsets)
            layout.append({'file':str(path.relative_to(ROOT)),'process':process,'envelope_mm':envelope,'reserved_margin_mm':margin,'parts':[p[0] for p in group],'translations_mm':offsets,'status':'PASS','scope':'Bounding-box geometric fit only. Supports, cupping, drainage, layer previews and process NOT RUN.'})
    manifest['parts']=rows;manifest['export_seconds']=time.time()-start;manifest['exports_pending']=False
    mf.write_text(json.dumps(manifest,indent=2));(ROOT/'records/geometry_layouts.json').write_text(json.dumps(layout,indent=2))
    App.closeDocument(d.Name)
    after=hashlib.sha256(master.read_bytes()).hexdigest()
    record={'status':'PASS' if sha==after else 'FAIL','native_sha256_before':sha,'native_sha256_after':after,'native_unchanged':sha==after,'seconds':time.time()-start,'part_count':len(rows),'layout_count':len(layout),'scope':'Saved native definitions exported. This is not the independent export readback check.'}
    (ROOT/'records/export_record.json').write_text(json.dumps(record,indent=2));print('EXPORT_DONE',record,flush=True)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path);p.add_argument('--body-only',action='store_true');a=p.parse_args();main(a.root,a.body_only);sys.stdout.flush();sys.stderr.flush();os._exit(0)
