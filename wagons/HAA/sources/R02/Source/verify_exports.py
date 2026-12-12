"""Validate and export a native FreeCAD physical-component manifest.

Usage:
  /usr/bin/python3 verify_exports.py MASTER.FCStd --manifest components.json --out OUTPUT

Manifest: [{"name":"NativeObjectName","print":true,"color":[0.7,0.7,0.7]}, ...]
Optional label, filename, explode:[dx,dy,dz] and preview fields are retained.
print:false objects are excluded from manufacturing files. If preview:true,
their mesh goes into preview_reference and is labelled as non-print geometry.
No source document is modified. No slicing or physical-print claim is made.
"""
from pathlib import Path
import argparse, json, math, platform, re, sys, traceback, zipfile
import xml.etree.ElementTree as ET
sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part, Mesh, MeshPart
from check_step_roundtrip import compare_step

CORE='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'

def bounds(shape):
 b=shape.optimalBoundingBox(False,False) if hasattr(shape,'optimalBoundingBox') else shape.BoundBox
 return [float(b.XMin),float(b.YMin),float(b.ZMin),float(b.XMax),float(b.YMax),float(b.ZMax)]

def maximum_difference(a,b):return max(abs(x-y) for x,y in zip(a,b))

def safe_name(value):return re.sub(r'[^A-Za-z0-9_.-]+','_',value).strip('._') or 'Component'

def shape_metrics(o):
 s=o.Shape;b=bounds(s)
 return {'name':o.Name,'label':o.Label,'native_type':o.TypeId,
  'is_null':s.isNull(),'is_valid':False if s.isNull() else s.isValid(),
  'solid_count':len(s.Solids),'volume_mm3':s.Volume,'bounds_mm':b,
  'bounds_method':'optimalBoundingBox(False,False)',
  'bbox_mm':[b[i+3]-b[i] for i in range(3)]}

def stable_mesh_volume(m):
 vertices,facets=m.Topology
 b=m.BoundBox;cx=(b.XMin+b.XMax)/2;cy=(b.YMin+b.YMax)/2;cz=(b.ZMin+b.ZMax)/2
 points=[(v.x-cx,v.y-cy,v.z-cz) for v in vertices]
 def tetra(t):
  a,b,c=(points[i] for i in t)
  return a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0])
 return math.fsum(tetra(t) for t in facets)/6

def mesh_metrics(m):
 return {'triangles':m.CountFacets,'vertices':m.CountPoints,'closed':bool(m.isSolid()),
  'components':m.countComponents(),'nonuniform_oriented_facets':m.countNonUniformOrientedFacets(),
  'volume_mm3':stable_mesh_volume(m),'FreeCAD_reported_volume_mm3':m.Volume,'bounds_mm':bounds(m)}

def colour_hex(rgb):
 vals=[max(0,min(255,round(float(x)*255))) for x in rgb]
 return '#'+''.join('%02X'%v for v in vals)+'FF'

def write_3mf(path,items,title='HAA R01'):
 """One object and build item for each physical source; all coordinates are mm."""
 from xml.sax.saxutils import escape
 materials=''.join('<base name="%s" displaycolor="%s"/>'%(escape(i['name']),colour_hex(i.get('color',[0.65,0.65,0.65]))) for i in items)
 lines=['<?xml version="1.0" encoding="UTF-8"?>',
  '<model unit="millimeter" xml:lang="en-GB" xmlns="'+CORE+'">',
  '<metadata name="Title">'+escape(title)+' geometry-only assembly; no supports or printer profile</metadata>',
  '<resources><basematerials id="1">'+materials+'</basematerials>']
 for idx,item in enumerate(items,2):
  m=Mesh.Mesh(str(item['absolute_stl_path']));vertices,facets=m.Topology
  lines.append('<object id="%d" name="%s" type="model" pid="1" pindex="%d"><mesh><vertices>'%(idx,escape(item['label']),idx-2))
  lines.extend('<vertex x="%.9f" y="%.9f" z="%.9f"/>'%(v.x,v.y,v.z) for v in vertices)
  lines.append('</vertices><triangles>')
  lines.extend('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(t) for t in facets)
  lines.append('</triangles></mesh></object>')
 lines.append('</resources><build>')
 lines.extend('<item objectid="%d"/>'%i for i in range(2,len(items)+2))
 lines.append('</build></model>')
 content_types='<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
 rels='<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  z.writestr('[Content_Types].xml',content_types);z.writestr('_rels/.rels',rels)
  z.writestr('3D/3dmodel.model','\n'.join(lines))

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('fcstd',type=Path);p.add_argument('--manifest',type=Path,required=True)
 p.add_argument('--out',type=Path,required=True)
 p.add_argument('--prefix',default='HAA_R01',help='Output assembly filename stem.')
 p.add_argument('--explode-factor-property',default=None,
  help='If manifest explode values are dimensionless factors, multiply them by this native mm property, e.g. Parameters.ExplodeGap.')
 args=p.parse_args()
 args.out.mkdir(parents=True,exist_ok=True)
 raw=json.loads(args.manifest.read_text())
 entries=raw['components'] if isinstance(raw,dict) else raw
 assert isinstance(entries,list) and entries,'Manifest must contain a nonempty list.'
 names=[e['name'] for e in entries]
 assert len(set(names))==len(names),'Repeated source names would export duplicate physical definitions.'
 errors=[];native=[];exported=[];preview=[]
 report={'source_fcstd':str(args.fcstd.resolve()),'component_manifest':str(args.manifest.resolve()),
  'FreeCAD_version':App.Version(),'OCC_version':Part.OCC_VERSION,'Python_version':platform.python_version(),
  'units':'mm','mesh_settings':{'linear_deflection_mm':0.005,'angular_deflection_degrees':2,'relative':False},
  'slicing':'NOT RUN','physical_print_and_fit':'NOT RUN','parameter_edit_and_link_checks':'Recorded separately by master builder',
  'errors':errors}
 doc=App.openDocument(str(args.fcstd.resolve()));doc.recompute()
 explode_scale=1.0
 if args.explode_factor_property:
  object_name,property_name=args.explode_factor_property.rsplit('.',1)
  control=doc.getObject(object_name)
  if control is None:raise ValueError('Unknown explode control object '+object_name)
  q=getattr(control,property_name);explode_scale=float(q.Value if hasattr(q,'Value') else q)
  report['explode_presentation']={'input':'dimensionless factors','native_control':args.explode_factor_property,
   'control_value_mm':explode_scale,'export_manifest_offsets':'absolute millimetres'}
 report['reopen_recompute']={'status':'PASS','invalid_or_error_objects':[
  {'name':o.Name,'state':list(o.State)} for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State]}
 if report['reopen_recompute']['invalid_or_error_objects']:
  report['reopen_recompute']['status']='FAIL';errors.append('Native document has error/invalid feature states.')
 physical=[]
 for e in entries:
  o=doc.getObject(e['name'])
  if o is None:
   errors.append('Missing native source '+e['name']);continue
  if not hasattr(o,'Shape'):
   errors.append('Source has no shape '+e['name']);continue
  if e.get('print',True):
   met=shape_metrics(o);native.append(met);physical.append(o)
   if met['is_null'] or not met['is_valid'] or met['solid_count']!=1 or met['volume_mm3']<=0:
    errors.append('Physical source is not one valid positive-volume solid: '+o.Name)
  if not e.get('print',True) and not e.get('preview',False):continue
  try:
   mesh=MeshPart.meshFromShape(Shape=o.Shape,LinearDeflection=0.005,AngularDeflection=math.radians(2),Relative=False)
   rel=Path('STL' if e.get('print',True) else 'preview_reference')/(safe_name(e.get('filename',e['name']))+'.stl')
   path=args.out/rel;path.parent.mkdir(parents=True,exist_ok=True);mesh.write(str(path))
   readback=Mesh.Mesh(str(path));met=mesh_metrics(readback)
   native_bounds=bounds(o.Shape);bbox_error=maximum_difference(met['bounds_mm'],native_bounds)
   item=dict(e);item.update({'label':e.get('label',o.Label),'stl':str(rel),'absolute_stl_path':str(path.resolve()),
    'mesh':met,'native_bounds_error_mm':bbox_error})
   item['explode_units']='mm'
   if args.explode_factor_property:
    item['explode_factors']=list(e.get('explode',[0,0,0]))
    item['explode_factor_property']=args.explode_factor_property
    item['explode_factor_value_mm']=explode_scale
    item['explode']=[float(f)*explode_scale for f in item['explode_factors']]
   if e.get('print',True):
    exported.append(item)
    if not met['closed'] or met['components']!=1 or met['nonuniform_oriented_facets']!=0:
     errors.append('STL closed/connectivity/orientation check failed: '+o.Name)
    if bbox_error>0.006:errors.append('STL bounding box differs from native by over 0.006 mm: '+o.Name)
   else:preview.append(item)
  except Exception as exc:errors.append('STL export/readback '+o.Name+': '+str(exc))
 report['native_components']=native;report['STL_components']=exported
 report['non_print_preview_meshes']=preview
 if physical:
  try:
   step_path=args.out/(args.prefix+'_Assembly.step')
   Part.export(physical,str(step_path));actual=Part.read(str(step_path))
   step=compare_step(physical,actual);step['file']=step_path.name;report['STEP']=step
   if step['status']!='PASS':errors.append('STEP reimport comparison failed.')
  except Exception as exc:report['STEP']={'status':'FAIL','error':str(exc)};errors.append('STEP export/readback failed.')
 if exported:
  three_path=args.out/(args.prefix+'_Geometry_Assembly.3mf')
  try:
   write_3mf(three_path,exported,args.prefix.replace('_',' '))
   with zipfile.ZipFile(three_path) as z:xml=ET.fromstring(z.read('3D/3dmodel.model'))
   objects=xml.findall('./{'+CORE+'}resources/{'+CORE+'}object')
   items=xml.findall('./{'+CORE+'}build/{'+CORE+'}item')
   expected_triangles=sum(e['mesh']['triangles'] for e in exported)
   xml_triangles=sum(len(o.findall('./{'+CORE+'}mesh/{'+CORE+'}triangles/{'+CORE+'}triangle')) for o in objects)
   aggregate=Mesh.Mesh(str(three_path));actual=mesh_metrics(aggregate)
   expected_volume=sum(e['mesh']['volume_mm3'] for e in exported)
   expected_bounds=[min(e['mesh']['bounds_mm'][i] for e in exported) for i in range(3)]+[max(e['mesh']['bounds_mm'][i] for e in exported) for i in range(3,6)]
   box_error=maximum_difference(actual['bounds_mm'],expected_bounds);vol_error=abs(actual['volume_mm3']-expected_volume)
   good=(xml.get('unit')=='millimeter' and len(objects)==len(exported) and len(items)==len(exported)
    and xml_triangles==expected_triangles and actual['triangles']==expected_triangles and box_error<1e-5
    and vol_error<max(0.001,expected_volume*1e-7) and actual['closed'])
   report['3MF']={'file':three_path.name,'status':'PASS' if good else 'FAIL','unit':xml.get('unit'),
    'object_count':len(objects),'build_item_count':len(items),'one_item_per_physical_source':True,
    'xml_triangles':xml_triangles,'expected_triangles':expected_triangles,'native_mesh_reimport':actual,
    'maximum_bound_error_mm':box_error,'absolute_volume_error_mm3':vol_error,
    'scope':'Geometry-only assembly at model datums; no support, packing, orientation or printer profile.'}
   if not good:errors.append('3MF roundtrip comparison failed.')
  except Exception as exc:report['3MF']={'status':'FAIL','error':str(exc)};errors.append('3MF export/readback failed.')
 report['summary']={'physical_sources':len(physical),'STL_parts':len(exported),
  'triangles':sum(e['mesh']['triangles'] for e in exported),'CAD_and_export_status':'FAIL' if errors else 'PASS'}
 (args.out/'export_validation.json').write_text(json.dumps(report,indent=2)+'\n')
 manifest_out={'units':'mm','assembly_coordinates':True,'components':exported+preview,
  'source_fcstd':str(args.fcstd.resolve()),'manufacturing_profile':'Geometry only; PreForm NOT RUN'}
 (args.out/'export_manifest.json').write_text(json.dumps(manifest_out,indent=2)+'\n')
 App.closeDocument(doc.Name)
 print(json.dumps(report['summary']),flush=True)
 for error in errors:print('FAIL: '+error,flush=True)
 return 2 if errors else 0

if __name__=='__main__':
 try:sys.exit(main())
 except Exception:
  traceback.print_exc();sys.exit(3)
