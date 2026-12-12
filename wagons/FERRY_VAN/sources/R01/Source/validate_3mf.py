"""Independent lib3mf readback of actual geometry-only 3MF delivery files.

Run with a Python environment providing lib3mf. Does not import FreeCAD.
"""
import json,hashlib,zipfile,math
from pathlib import Path
import xml.etree.ElementTree as ET
import lib3mf
ROOT=Path(__file__).resolve().parents[1]
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
def main():
    w=lib3mf.get_wrapper();manifest=json.loads((ROOT/'records/export_manifest.json').read_text());records=[]
    for layout in manifest['layouts']:
        path=ROOT/layout['path'];model=w.CreateModel();reader=model.QueryReader('3mf');reader.ReadFromFile(str(path))
        with zipfile.ZipFile(path) as z:xml=ET.fromstring(z.read('3D/3dmodel.model'))
        it=model.GetMeshObjects();objects=[]
        while it.MoveNext():
            obj=it.GetCurrentMeshObject();name=obj.GetName();expected=next(p for p in manifest['parts'] if p['id']==name)
            vertices=[tuple(obj.GetVertex(i).Coordinates) for i in range(obj.GetVertexCount())]
            bb=[min(p[j] for p in vertices) for j in range(3)]+[max(p[j] for p in vertices) for j in range(3)]
            dims=[bb[j+3]-bb[j] for j in range(3)];delta=max(abs(a-b) for a,b in zip(dims,expected['print_bbox_mm']))
            row={'id':name,'vertices':obj.GetVertexCount(),'triangles':obj.GetTriangleCount(),'manifold_and_oriented':obj.IsManifoldAndOriented(),'bbox_mm':bb,'dimension_difference_from_stl_mm':delta}
            row['status']='PASS' if row['manifold_and_oriented'] and row['triangles']==expected['triangles'] and delta<.001 else 'FAIL';objects.append(row)
        warnings=[reader.GetWarning(i) for i in range(reader.GetWarningCount())]
        build=model.GetBuildItems();n=0
        while build.MoveNext():n+=1
        records.append({'path':layout['path'],'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'xml_unit':xml.attrib['unit'],'lib3mf_unit_enum':model.GetUnit(),'warnings':warnings,'objects':objects,'build_item_count':n,'expected_object_count':len(layout['items']),'status':'PASS' if not warnings and all(o['status']=='PASS' for o in objects) and len(objects)==n==len(layout['items']) and xml.attrib['unit']=='millimeter' else 'FAIL'})
    result={'status':'PASS' if all(r['status']=='PASS' for r in records) else 'FAIL','reader':'lib3mf','version':w.GetLibraryVersion(),'layouts':records,'scope':'Read actual delivery archive and mesh objects using independent lib3mf; geometry-only layout, not prepared PreForm/Bambu slicer job.'}
    (ROOT/'records/3mf_validation.json').write_text(json.dumps(result,indent=2));print(json.dumps({'status':result['status'],'layouts':[(r['path'],r['status'],len(r['objects'])) for r in records]},indent=2))
if __name__=='__main__':main()
