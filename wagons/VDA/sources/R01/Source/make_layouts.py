"""Create geometry-only 3MF review layouts from the delivered STL files.

No supports, exposures, toolpaths or machine profile are included. Standard
3MF core XML is written explicitly, then independently checked on readback.
"""
from pathlib import Path
import json,hashlib,zipfile,xml.etree.ElementTree as ET
import numpy as np
import trimesh
ROOT=Path(__file__).resolve().parents[1]
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',NS)


def write_3mf(path,items):
    model=ET.Element('{%s}model'%NS,{'unit':'millimeter','xml:lang':'en-GB'})
    meta=ET.SubElement(model,'{%s}metadata'%NS,{'name':'Title'});meta.text=path.stem+' | GEOMETRY ONLY; supports and machine settings NOT supplied'
    resources=ET.SubElement(model,'{%s}resources'%NS);build=ET.SubElement(model,'{%s}build'%NS)
    for i,(part,mesh) in enumerate(items,1):
        obj=ET.SubElement(resources,'{%s}object'%NS,{'id':str(i),'type':'model','name':part['id']})
        node=ET.SubElement(obj,'{%s}mesh'%NS);vs=ET.SubElement(node,'{%s}vertices'%NS);ts=ET.SubElement(node,'{%s}triangles'%NS)
        for xyz in mesh.vertices:ET.SubElement(vs,'{%s}vertex'%NS,dict(zip(('x','y','z'),(format(float(v),'.9g') for v in xyz))))
        for face in mesh.faces:ET.SubElement(ts,'{%s}triangle'%NS,dict(zip(('v1','v2','v3'),map(str,face))))
        ET.SubElement(build,'{%s}item'%NS,{'objectid':str(i)})
    types=b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rels=b'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml',types);z.writestr('_rels/.rels',rels)
        z.writestr('3D/3dmodel.model',ET.tostring(model,encoding='utf-8',xml_declaration=True))


def pack(parts,bed):
    x=y=5.;row_h=0.;placed=[];records=[]
    # Long items first; rotate local long side to X for shelf packing.
    prepared=[]
    for p in parts:
        m=trimesh.load_mesh(ROOT/p['stl'],process=True)
        if m.extents[1]>m.extents[0]:m.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,0,1]))
        m.apply_translation(-m.bounds[0]);prepared.append((p,m))
    prepared.sort(key=lambda item:(-item[1].extents[0],-item[1].extents[1]))
    for p,m in prepared:
        w,h,z=m.extents
        if x+w>bed[0]-5:x=5.;y+=row_h+5.;row_h=0.
        if y+h>bed[1]-5:raise ValueError('Plate does not fit '+p['id'])
        m.apply_translation([x,y,0]);placed.append((p,m));records.append({'id':p['id'],'bounds':m.bounds.tolist(),'triangles':len(m.faces)})
        x+=w+5.;row_h=max(row_h,h)
    return placed,records


def main():
    manifest=json.loads((ROOT/'evidence/build_manifest.json').read_text())
    groups=[('VDA_R01_Resin_Shells',[p for p in manifest['parts'] if p['id'].startswith(('01_','02_'))],(200,125)),
        ('VDA_R01_Resin_Details',[p for p in manifest['parts'] if p['process'].lower()=='resin' and not p['id'].startswith(('01_','02_'))],(200,125)),
        ('VDA_R01_FDM_Trial_Layout',[p for p in manifest['parts'] if p['process'].lower()=='fdm'],(256,256))]
    report=[]
    for name,parts,bed in groups:
        placed,records=pack(parts,bed);path=ROOT/'exports/3mf'/(name+'.3mf');write_3mf(path,placed)
        with zipfile.ZipFile(path) as z:
            root=ET.fromstring(z.read('3D/3dmodel.model'))
            objects=root.findall('.//{%s}object'%NS);vs=root.findall('.//{%s}vertex'%NS)
            triangles=root.findall('.//{%s}triangle'%NS)
        report.append({'file':str(path.relative_to(ROOT)),'objects':len(objects),'vertices':len(vs),'triangles':len(triangles),
            'expected_triangles':sum(len(m.faces) for p,m in placed),'bed_mm':list(bed),'placements':records,
            'bounds_pass':all(np.all(m.bounds[0]>=-1e-6) and m.bounds[1,0]<=bed[0] and m.bounds[1,1]<=bed[1] for p,m in placed),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'scope':'Geometry-only arrangement, not resin support review or Bambu machine job'})
    (ROOT/'evidence/3mf_layout_validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))


if __name__=='__main__':main()
