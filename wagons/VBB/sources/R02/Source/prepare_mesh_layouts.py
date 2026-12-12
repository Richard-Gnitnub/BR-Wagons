"""Inspect actual STL topology and write geometry-only 3MF review layouts.

No supports, material settings or machine instructions are included.  Layout
coordinates use millimetres and retain the native-to-print transform in manifest.
"""
from pathlib import Path
import json,struct,zipfile,hashlib,math
import xml.etree.ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',NS)

def read_mesh(path):
    b=Path(path).read_bytes();n=struct.unpack_from('<I',b,80)[0]
    dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
    tri=np.frombuffer(b,dtype=dt,count=n,offset=84)['v'].astype(float)
    # Preserve the binary STL's exact float32 coordinates. Decimal rounding here
    # needlessly perturbs fine facets before the XML serialisation stage.
    vertices,idx=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    faces=idx.reshape(-1,3)
    return vertices,faces

def audit(v,f):
    edges=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]);se=np.sort(edges,axis=1)
    unique,inv,counts=np.unique(se,axis=0,return_inverse=True,return_counts=True)
    signs=np.where(edges[:,0]<edges[:,1],1,-1);balance=np.bincount(inv,weights=signs,minlength=len(unique))
    p=v[f];vol=float(np.einsum('ij,ij->i',p[:,0],np.cross(p[:,1],p[:,2])).sum()/6)
    area2=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
    parent=np.arange(len(v))
    def find(a):
        while parent[a]!=a:parent[a]=parent[parent[a]];a=parent[a]
        return a
    for a,b in unique:
        ra,rb=find(a),find(b)
        if ra!=rb:parent[ra]=rb
    components=len({find(a) for a in range(len(v))})
    bad=int((counts!=2).sum());orientation=int((balance!=0).sum());deg=int((area2<1e-10).sum())
    return {'vertices':len(v),'triangles':len(f),'components':components,'boundary_or_nonmanifold_edges':bad,'unbalanced_oriented_edges':orientation,'degenerate_triangles':deg,'signed_volume_mm3':vol,'bbox':v.min(0).tolist()+v.max(0).tolist(),'pass':bad==0 and orientation==0 and deg==0 and components==1 and vol>0}

def pack(parts,w,h,gap=4,margin=5):
    # First-fit shelves, retaining useful spare space alongside the large shell.
    plates=[]
    for p in sorted(parts,key=lambda x:max(x['size'][0:2]),reverse=True):
        pw,ph=p['size'][:2];placed=False
        for plate in plates:
            for row in plate['rows']:
                if ph<=row['height']+1e-6 and row['x']+pw<=w-margin:
                    p['plate_xy']=[row['x']+pw/2,row['y']+ph/2];row['x']+=pw+gap;plate['parts'].append(p);placed=True;break
            if placed:break
            y=margin+sum(r['height']+gap for r in plate['rows'])
            if y+ph<=h-margin:
                p['plate_xy']=[margin+pw/2,y+ph/2];plate['rows'].append({'x':margin+pw+gap,'y':y,'height':ph});plate['parts'].append(p);placed=True;break
        if not placed:
            if pw>w-2*margin or ph>h-2*margin:raise ValueError('Part exceeds layout: '+p['id'])
            p['plate_xy']=[margin+pw/2,margin+ph/2];plates.append({'rows':[{'x':margin+pw+gap,'y':margin,'height':ph}],'parts':[p]})
    return plates

def write3mf(path,parts,title):
    # Stream the same explicit geometry into the ZIP member. Fine fixing heads
    # produce millions of facets; a full XML object tree needlessly duplicates
    # that geometry in memory. The readback below independently checks it.
    from xml.sax.saxutils import escape, quoteattr
    ctype='<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rels='<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        z.writestr('[Content_Types].xml',ctype);z.writestr('_rels/.rels',rels)
        with z.open('3D/3dmodel.model','w') as stream:
            def put(s):stream.write(s.encode('utf-8'))
            def chunks(rows):
                batch=[]
                for row in rows:
                    batch.append(row)
                    if len(batch)>=4096:put(''.join(batch));batch=[]
                if batch:put(''.join(batch))
            put('<?xml version="1.0" encoding="UTF-8"?><model xmlns="'+NS+'" unit="millimeter" xml:lang="en-GB">')
            put('<metadata name="Title">'+escape(title)+'</metadata>')
            put('<metadata name="Description">Geometry-only layout. No supports, resin/material settings, exposure calibration, slicing or printer qualification. Native master is VBB_R02.FCStd.</metadata><resources>')
            for i,p in enumerate(parts,1):
                v,f=p['mesh']
                put('<object id="'+str(i)+'" type="model" name='+quoteattr(p['id'])+'><mesh><vertices>')
                # Twelve significant digits preserve every source float32 value
                # on readback. Seven can collapse nearby points at |X|~60 mm.
                chunks('<vertex x="'+format(x,'.12g')+'" y="'+format(y,'.12g')+'" z="'+format(zz,'.12g')+'"/>' for x,y,zz in v)
                put('</vertices><triangles>')
                chunks('<triangle v1="'+str(a)+'" v2="'+str(b)+'" v3="'+str(c)+'"/>' for a,b,c in f)
                put('</triangles></mesh></object>')
            put('</resources><build>')
            for i,p in enumerate(parts,1):
                x,y=p['plate_xy']
                put('<item objectid="'+str(i)+'" transform="1 0 0 0 1 0 0 0 1 %.6f %.6f 0"/>'%(x,y))
            put('</build></model>')

def readback(path):
    with zipfile.ZipFile(path) as z:root=ET.fromstring(z.read('3D/3dmodel.model'))
    ns={'m':NS};results=[]
    for o in root.findall('m:resources/m:object',ns):
        v=np.array([[float(p.attrib[a]) for a in ['x','y','z']] for p in o.findall('m:mesh/m:vertices/m:vertex',ns)])
        f=np.array([[int(p.attrib[a]) for a in ['v1','v2','v3']] for p in o.findall('m:mesh/m:triangles/m:triangle',ns)])
        results.append({'id':o.attrib['name'],**audit(v,f)})
    return {'unit':root.attrib['unit'],'object_count':len(results),'meshes':results,'pass':all(x['pass'] for x in results)}

def main():
    mf=json.loads((ROOT/'evidence'/'build_manifest.json').read_text());result={'stl':[],'three_mf':[],'layouts':[],'three_mf_coordinate_significant_digits':12,'vertex_source':'Exact binary STL float32 values, indexed without decimal rounding'}
    allparts=[]
    for p in mf['parts']:
        v,f=read_mesh(ROOT/p['stl']);r=audit(v,f);delta=abs(r['signed_volume_mm3']-p['volume_mm3'])/p['volume_mm3']
        r.update({'id':p['id'],'file':p['stl'],'volume_relative_difference':delta});r['pass'] &=delta<.01
        result['stl'].append(r)
        allparts.append(p|{'mesh':(v,f),'size':v.max(0)-v.min(0)})
        print('AUDITED_STL',p['id'],len(f),'triangles','PASS' if r['pass'] else 'FAIL',flush=True)
    for process,bed in [('resin',(200,125,235)),('fdm',(256,256,256))]:
        for i,pl in enumerate(pack([p for p in allparts if p['process']==process],*bed[:2]),1):
            name='VBB_R02_%s_plate_%02d.3mf'%(process,i);path=ROOT/'exports'/name
            print('WRITING_3MF',name,len(pl['parts']),'objects',flush=True)
            write3mf(path,pl['parts'],'VBB R02 | '+process+' geometry-only plate '+str(i))
            back=readback(path);back['file']='exports/'+name;result['three_mf'].append(back)
            print('READ_BACK_3MF',name,'PASS' if back['pass'] else 'FAIL',flush=True)
            result['layouts'].append({'file':'exports/'+name,'bed_mm':bed,'supports':False,'sliced':False,'parts':[{'id':p['id'],'xy':p['plate_xy'],'size_mm':p['size'].tolist()} for p in pl['parts']]})
    result['pass']=all(x['pass'] for x in result['stl']+result['three_mf'])
    (ROOT/'evidence'/'mesh_and_layout_checks.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'passed':result['pass'],'stl_files':len(result['stl']),'3mf_files':len(result['three_mf']),'bad':[x['id'] for x in result['stl'] if not x['pass']]}),flush=True)

if __name__=='__main__':main()
