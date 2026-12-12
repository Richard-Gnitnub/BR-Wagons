"""Export the authoritative BR Ferry Van components, with explicit tessellation.

STL print files have declared mm dimensions and minimum Z=0. STEP retains the
rail datums. 3MF is geometry only, with each solid separate; no support, resin,
slicer profile or cure settings are implied. Real files are read back later.
"""
import os,sys,json,math,hashlib,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
for p in ('/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib'):
    if Path(p).exists():sys.path.insert(0,p)
import FreeCAD as App,Part,Mesh,MeshPart
V=App.Vector
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',NS)

def mesh_settings(ident):
    return (.005,2) if ident.startswith(('02_','24_','91_')) else (.01,5)

def write_3mf(path,items):
    model=ET.Element('{'+NS+'}model',{'unit':'millimeter','{http://www.w3.org/XML/1998/namespace}lang':'en-GB'})
    ET.SubElement(model,'{'+NS+'}metadata',{'name':'Title'}).text='BR Ferry Van R01 geometry-only layout'
    ET.SubElement(model,'{'+NS+'}metadata',{'name':'Description'}).text='Separate components in mm. Not a supported or sliced printer job. Orientations and hardware require physical trials.'
    resources=ET.SubElement(model,'{'+NS+'}resources');build=ET.SubElement(model,'{'+NS+'}build')
    x=8.0;y=8.0;rowh=0.0;placements=[]
    for oid,item in enumerate(items,1):
        mesh=Mesh.Mesh(str(item['path']));bb=mesh.BoundBox
        if x+bb.XLength+8>240 and x>8:x=8.;y+=rowh+8;rowh=0
        tx=x-bb.XMin;ty=y-bb.YMin;tz=-bb.ZMin
        obj=ET.SubElement(resources,'{'+NS+'}object',{'id':str(oid),'type':'model','name':item['id']})
        m=ET.SubElement(obj,'{'+NS+'}mesh');vs=ET.SubElement(m,'{'+NS+'}vertices');ts=ET.SubElement(m,'{'+NS+'}triangles')
        verts,faces=mesh.Topology
        for p in verts:ET.SubElement(vs,'{'+NS+'}vertex',{'x':format(p.x,'.9g'),'y':format(p.y,'.9g'),'z':format(p.z,'.9g')})
        for f in faces:ET.SubElement(ts,'{'+NS+'}triangle',{'v1':str(f[0]),'v2':str(f[1]),'v3':str(f[2])})
        tr='1 0 0 0 1 0 0 0 1 %.9g %.9g %.9g'%(tx,ty,tz)
        ET.SubElement(build,'{'+NS+'}item',{'objectid':str(oid),'transform':tr})
        placements.append({'id':item['id'],'object_id':oid,'translation':[tx,ty,tz],'bbox_mm':[bb.XLength,bb.YLength,bb.ZLength]})
        x+=bb.XLength+8;rowh=max(rowh,bb.YLength)
    modelxml=ET.tostring(model,encoding='utf-8',xml_declaration=True)
    content=b'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rel=b'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml',content);z.writestr('_rels/.rels',rel);z.writestr('3D/3dmodel.model',modelxml)
    return {'path':str(path),'items':placements,'scope':'Geometry-only parts layout; not a single build plate and not a slicer job.'}

def export_document(doc,root):
    root=Path(root);man=json.loads((root/'records/build_manifest.json').read_text());out=[];references=[]
    for folder in ('exports/assembly','exports/resin','exports/fdm','exports/3mf','exports/step_parts'): (root/folder).mkdir(parents=True,exist_ok=True)
    for reference,rows in [(False,man['parts']),(True,man['references'])]:
        for item in rows:
            ob=doc.getObject(item['object_name']);sh=ob.Shape.copy();ident=item['id'];lin,ang=mesh_settings(ident)
            am=MeshPart.meshFromShape(Shape=sh,LinearDeflection=lin,AngularDeflection=math.radians(ang),Relative=False)
            assembly_path=root/'exports/assembly'/(ident+'.stl');am.write(str(assembly_path))
            row={**item,'assembly_stl':str(assembly_path.relative_to(root)),'linear_deflection_mm':lin,'angular_deflection_degrees':ang,'relative':False,'assembly_triangles':am.CountFacets}
            if not reference:
                rot=None
                if ident.startswith('14_'):rot=[1,0,0,90 if ident.endswith('L') else -90]
                elif ident=='05_StructuralFloor':rot=[1,0,0,180]
                elif ident.startswith('03_'):rot=[1,0,0,90 if ident.endswith('R') else -90]
                if rot:sh.rotate(V(),V(*rot[:3]),rot[3])
                bb=sh.optimalBoundingBox(False,False);offset=[-bb.Center.x,-bb.Center.y,-bb.ZMin];sh.translate(V(*offset))
                pm=MeshPart.meshFromShape(Shape=sh,LinearDeflection=lin,AngularDeflection=math.radians(ang),Relative=False)
                path=root/'exports'/item['process']/(ident+'.stl');pm.write(str(path))
                step=root/'exports/step_parts'/(ident+'.step');ob.Shape.exportStep(str(step))
                row.update(stl=str(path.relative_to(root)),step=str(step.relative_to(root)),triangles=pm.CountFacets,rotation_axis_angle=rot,translation_to_print=offset,print_bbox_mm=[pm.BoundBox.XLength,pm.BoundBox.YLength,pm.BoundBox.ZLength])
            (references if reference else out).append(row)
            print('EXPORT',ident,am.CountFacets,flush=True)
    step=root/'exports/BR_Ferry_Van_R01_Assembly.step'
    Part.export([doc.getObject(p['object_name']) for p in man['parts'] if not p.get('coupon')],str(step))
    layouts=[]
    for process in ('resin','fdm'):
        items=[{'id':r['id'],'path':root/r['stl']} for r in out if r['process']==process]
        path=root/'exports/3mf'/('BR_Ferry_Van_R01_'+process+'_geometry.3mf')
        layout=write_3mf(path,items);layout['path']=str(path.relative_to(root));layouts.append(layout)
    result={'runtime':App.Version(),'parts':out,'references':references,'assembly_step':str(step.relative_to(root)),'layouts':layouts,'units':'millimetres; STL has no native unit tag, 3MF unit=millimeter; STEP mm retained','mesh_scope':'Requested deflection is a tessellation target, not a measured error bound or printer accuracy.'}
    (root/'records/export_manifest.json').write_text(json.dumps(result,indent=2));return result

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);args=p.parse_args()
    d=App.openDocument(str(args.root/'BR_Ferry_Van_R01.FCStd'));d.recompute();export_document(d,args.root)
    sys.stdout.flush();sys.stderr.flush();os._exit(0)
