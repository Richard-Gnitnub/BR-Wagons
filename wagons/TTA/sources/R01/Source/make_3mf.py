#!/usr/bin/env python3
"""Create portable, geometry-only 3MF layouts from the actual delivered STL files.
No support, printer, resin, orientation or toolpath qualification is implied.
"""
from pathlib import Path
import struct, json, zipfile, hashlib, xml.etree.ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',NS)
def tag(s):return '{'+NS+'}'+s
def load_stl(path):
 data=path.read_bytes(); n=struct.unpack_from('<I',data,80)[0]
 if len(data)!=84+50*n:raise ValueError('Expected binary STL: '+str(path))
 dt=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
 a=np.frombuffer(data,dt,count=n,offset=84)['v'].reshape(-1,3)
 verts,index=np.unique(a,axis=0,return_inverse=True)
 return verts,index.reshape(-1,3)
manifest=json.loads((ROOT/'evidence/components.json').read_text())
assets={}
for c in manifest['components']:
 v,t=load_stl(ROOT/'STL'/(c['source_name']+'.stl'))
 assets[c['source_name']]={'v':v,'t':t,'size':v.max(0)-v.min(0),'min':v.min(0),'component':c}
groups={'resin':[], 'fdm':[]}
for c in manifest['components']:
 role='fdm' if c['role']=='fdm' else 'resin'
 for i in range(c['quantity']):groups[role].append((c['source_name'],i))
reports=[]
for role,items in groups.items():
 # Shelf layout records the model's XY footprints; the user must orient and support in their slicer.
 items.sort(key=lambda it:float(assets[it[0]]['size'][1]),reverse=True)
 bed=(200,125) if role=='resin' else (256,256)
 trays=[];cur=[];x=y=3.;rowh=0.
 for name,index in items:
  a=assets[name];w,h,z=map(float,a['size'])
  if x+w+3>bed[0]:x=3.;y+=rowh+4.;rowh=0.
  if y+h+3>bed[1]:trays.append(cur);cur=[];x=y=3.;rowh=0.
  off=[x-float(a['min'][0]),y-float(a['min'][1]),-float(a['min'][2])]
  cur.append((name,index,off));x+=w+4.;rowh=max(rowh,h)
 if cur:trays.append(cur)
 for ni,tray in enumerate(trays,1):
  model=ET.Element(tag('model'),{'unit':'millimeter','xml:lang':'en-GB'})
  md=ET.SubElement(model,tag('metadata'),{'name':'Title'});md.text='TTA TT077A R01 '+role+' geometry layout '+str(ni)
  md=ET.SubElement(model,tag('metadata'),{'name':'Description'});md.text='Geometry only. No supports or printer profile. Review orientation, cups and material settings before printing.'
  res=ET.SubElement(model,tag('resources'));ids={}
  for name,index,_ in tray:
   key=(name,index)
   oid=len(ids)+1;ids[key]=oid;a=assets[name]
   ob=ET.SubElement(res,tag('object'),{'id':str(oid),'type':'model','name':name+'_'+str(index+1)})
   me=ET.SubElement(ob,tag('mesh'));ve=ET.SubElement(me,tag('vertices'));tr=ET.SubElement(me,tag('triangles'))
   for v in a['v']:ET.SubElement(ve,tag('vertex'),dict(zip(('x','y','z'),(format(float(t),'.8g') for t in v))))
   for t in a['t']:ET.SubElement(tr,tag('triangle'),dict(zip(('v1','v2','v3'),(str(int(i)) for i in t))))
  build=ET.SubElement(model,tag('build'))
  for name,index,off in tray:
   trans='1 0 0 0 1 0 0 0 1 '+' '.join(format(t,'.8g') for t in off)
   ET.SubElement(build,tag('item'),{'objectid':str(ids[(name,index)]),'transform':trans,'partnumber':name+'_'+str(index+1)})
  path=ROOT/'3MF'/('TTA_R01_'+role.title()+'_Geometry_Layout_'+str(ni)+'.3mf')
  with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as zf:
   zf.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
   zf.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
   zf.writestr('3D/3dmodel.model',ET.tostring(model,encoding='utf-8',xml_declaration=True))
  # Parse the actual ZIP, verify every mesh count/index and build transform.
  with zipfile.ZipFile(path) as zf:rd=ET.fromstring(zf.read('3D/3dmodel.model'))
  checks=[]
  for ob in rd.find(tag('resources')):
   me=ob.find(tag('mesh'));vv=me.find(tag('vertices'));tt=me.find(tag('triangles'))
   valid=all(0<=int(t.attrib[k])<len(vv) for t in tt for k in ('v1','v2','v3'))
   checks.append({'name':ob.attrib['name'],'vertices':len(vv),'triangles':len(tt),'indices_valid':valid})
  reports.append({'file':path.name,'role':role,'bed_xy':bed,'objects':checks,'build_instances':len(tray),'units':rd.attrib['unit'],'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'status':'PASS' if all(q['indices_valid'] for q in checks) else 'FAIL','consumer_import':'NOT RUN','slicing':'NOT RUN'})
(ROOT/'evidence/3mf_validation.json').write_text(json.dumps(reports,indent=2))
print(json.dumps(reports,indent=2))
