"""Geometry-only 3MF review layouts of the delivered STL parts.

Python3 + NumPy. No supports, exposure data, resin profile, filament profile or
toolpaths. These are inspection layouts, not approved print preparation.
"""
from pathlib import Path
import json, hashlib, struct, zipfile, xml.etree.ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',NS)


def triangles(path):
    blob=path.read_bytes();n=struct.unpack_from('<I',blob,80)[0]
    if len(blob)!=84+n*50:raise ValueError('Expected binary STL '+str(path))
    dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
    return np.frombuffer(blob,dtype=dt,count=n,offset=84)['v'].astype(float).copy()


def pack(rows,bed):
    prepared=[]
    for row in rows:
        tri=triangles(ROOT/row['stl']);pts=tri.reshape(-1,3)
        lo=pts.min(0);hi=pts.max(0)
        if hi[1]-lo[1]>hi[0]-lo[0]:
            tri=tri@np.array([[0,1,0],[-1,0,0],[0,0,1]],float)
        tri-=tri.reshape(-1,3).min(0)
        size=tri.reshape(-1,3).max(0)
        prepared.append((row,tri,size))
    prepared.sort(key=lambda item:(-item[2][0],-item[2][1]))
    x=y=5.;rowheight=0.;placed=[];records=[]
    for row,tri,size in prepared:
        if x+size[0]>bed[0]-5:x=5.;y+=rowheight+5.;rowheight=0.
        if y+size[1]>bed[1]-5:raise ValueError('Layout does not fit '+row['id'])
        tri+=[x,y,0]
        lo=tri.reshape(-1,3).min(0);hi=tri.reshape(-1,3).max(0)
        placed.append((row,tri));records.append({'id':row['id'],'bounds':[lo.tolist(),hi.tolist()],'triangles':len(tri)})
        x+=size[0]+5.;rowheight=max(rowheight,size[1])
    return placed,records


def write(path,items):
    model=ET.Element('{%s}model'%NS,{'unit':'millimeter','xml:lang':'en-GB'})
    ET.SubElement(model,'{%s}metadata'%NS,{'name':'Title'}).text=path.stem+' | GEOMETRY ONLY'
    ET.SubElement(model,'{%s}metadata'%NS,{'name':'Description'}).text='Review layout. No supports, toolpaths, material settings or machine preparation. Coupons require cured physical trials.'
    resources=ET.SubElement(model,'{%s}resources'%NS);build=ET.SubElement(model,'{%s}build'%NS)
    for i,(row,tri) in enumerate(items,1):
        verts,inv=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True);faces=inv.reshape(-1,3)
        ob=ET.SubElement(resources,'{%s}object'%NS,{'id':str(i),'type':'model','name':row['id']})
        mesh=ET.SubElement(ob,'{%s}mesh'%NS);vs=ET.SubElement(mesh,'{%s}vertices'%NS);ts=ET.SubElement(mesh,'{%s}triangles'%NS)
        for v in verts:ET.SubElement(vs,'{%s}vertex'%NS,dict(zip(('x','y','z'),(format(a,'.10g') for a in v))))
        for f in faces:ET.SubElement(ts,'{%s}triangle'%NS,dict(zip(('v1','v2','v3'),map(str,f))))
        ET.SubElement(build,'{%s}item'%NS,{'objectid':str(i)})
    types=b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rels=b'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml',types);z.writestr('_rels/.rels',rels)
        z.writestr('3D/3dmodel.model',ET.tostring(model,encoding='utf-8',xml_declaration=True))


def main():
    m=json.loads((ROOT/'records/build_manifest.json').read_text())
    groups=[('VBA_R01_Resin_Shells',[r for r in m['parts'] if r['id'].startswith(('01_','02_'))],[200,125]),
            ('VBA_R01_Resin_Details',[r for r in m['parts'] if r['process'].lower()=='resin' and not r['id'].startswith(('01_','02_'))],[200,125]),
            ('VBA_R01_FDM_Trial_Layout',[r for r in m['parts'] if r['process'].lower()=='fdm'],[256,256])]
    report=[]
    for name,rows,bed in groups:
        items,records=pack(rows,bed);path=ROOT/'exports/3mf'/(name+'.3mf');path.parent.mkdir(exist_ok=True,parents=True)
        write(path,items)
        report.append({'file':str(path.relative_to(ROOT)),'objects':len(rows),'triangles':sum(len(t) for r,t in items),'bed_mm':bed,'placements':records,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'scope':'GEOMETRY ONLY; no supports or machine/material settings'})
        print(name,len(rows),'objects',flush=True)
    (ROOT/'records/3mf_layout_validation.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':main()
