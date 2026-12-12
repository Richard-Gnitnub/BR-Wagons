"""Read the delivered STL and STEP files and compare them with the native master."""
import os,sys,json,hashlib,math,time
from pathlib import Path
for p in ('/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib'):
    if Path(p).exists():sys.path.insert(0,p)
import FreeCAD as App,Part,Mesh
from mesh_intersections import audit as intersection_audit
V=App.Vector
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bbox(s):
    b=s.optimalBoundingBox(False,False) if hasattr(s,'optimalBoundingBox') else s.BoundBox
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def main():
    started=time.time();doc=App.openDocument(str(ROOT/'BR_Ferry_Van_R01.FCStd'));doc.recompute()
    manifest=json.loads((ROOT/'records/export_manifest.json').read_text());rows=[];failures=[]
    for p in manifest['parts']:
        ident=p['id'];path=ROOT/p['stl'];m=Mesh.Mesh(str(path));source=doc.getObject(p['object_name']).Shape.copy()
        if p['rotation_axis_angle']:
            a=p['rotation_axis_angle'];source.rotate(V(),V(*a[:3]),a[3])
        source.translate(V(*p['translation_to_print']))
        nativebox=bbox(source);meshbox=bbox(m);boxdiff=max(abs(a-b) for a,b in zip(nativebox,meshbox));volerr=abs(m.Volume-source.Volume)/source.Volume
        row={'id':ident,'stl':p['stl'],'sha256':sha(path),'triangles':m.CountFacets,'vertices':m.CountPoints,'components':m.countComponents(),'solid':m.isSolid(),'non_manifold':m.hasNonManifolds(),'inconsistent_orientation':m.hasNonUniformOrientedFacets(),'self_intersections':m.hasSelfIntersections(),'native_bbox':nativebox,'readback_bbox':meshbox,'maximum_bbox_difference_mm':boxdiff,'native_volume_mm3':source.Volume,'mesh_volume_mm3':m.Volume,'relative_volume_difference':volerr,'z0_error_mm':abs(meshbox[2]),'unit_scope':'STL has no unit tag; manifest and readback dimensions are millimetres.'}
        row['intersection_refinement']=intersection_audit(m)
        row['status']='PASS' if row['solid'] and row['components']==1 and not row['non_manifold'] and not row['inconsistent_orientation'] and row['intersection_refinement']['status']=='PASS' and boxdiff<.031 and volerr<.01 and abs(meshbox[2])<.02 else 'FAIL'
        apath=ROOT/p['assembly_stl'];am=Mesh.Mesh(str(apath));orig=doc.getObject(p['object_name']).Shape
        ab=max(abs(a-b) for a,b in zip(bbox(am),bbox(orig)));av=abs(am.Volume-orig.Volume)/orig.Volume
        ar={'path':p['assembly_stl'],'sha256':sha(apath),'solid':am.isSolid(),'components':am.countComponents(),'non_manifold':am.hasNonManifolds(),'inconsistent_orientation':am.hasNonUniformOrientedFacets(),'self_intersections':am.hasSelfIntersections(),'maximum_bbox_difference_mm':ab,'relative_volume_difference':av}
        ar['intersection_refinement']=intersection_audit(am)
        ar['status']='PASS' if ar['solid'] and ar['components']==1 and not ar['non_manifold'] and not ar['inconsistent_orientation'] and ar['intersection_refinement']['status']=='PASS' and ab<.031 and av<.01 else 'FAIL'
        row['assembly_stl_readback']=ar
        step=ROOT/p['step'];s=Part.read(str(step));orig=doc.getObject(p['object_name']).Shape
        row['step']={'path':p['step'],'sha256':sha(step),'valid':s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,'native_volume_mm3':orig.Volume,'max_bbox_difference_mm':max(abs(a-b) for a,b in zip(bbox(s),bbox(orig))),'relative_volume_difference':abs(s.Volume-orig.Volume)/orig.Volume}
        row['step']['relative_volume_criterion']=1e-5
        row['step']['criterion_note']='0.001% accommodates numerical integration of spherical/trimmed surfaces; independent bounding-box agreement remains1e-5mm.'
        row['step']['status']='PASS' if s.isValid() and len(s.Solids)==1 and row['step']['relative_volume_difference']<1e-5 and row['step']['max_bbox_difference_mm']<1e-5 else 'FAIL'
        if row['status']!='PASS' or row['step']['status']!='PASS' or ar['status']!='PASS':failures.append(ident)
        rows.append(row);print('READBACK',ident,row['status'],row['step']['status'],flush=True)
    step=ROOT/manifest['assembly_step'];ss=Part.read(str(step));phys=[p for p in manifest['parts'] if not p.get('coupon')];vol=sum(doc.getObject(p['object_name']).Shape.Volume for p in phys)
    assembly={'path':manifest['assembly_step'],'sha256':sha(step),'valid':ss.isValid(),'solids':len(ss.Solids),'expected_solids':len(phys),'volume_mm3':ss.Volume,'expected_sum_volume_mm3':vol,'relative_volume_difference':abs(ss.Volume-vol)/vol,'bbox':bbox(ss)}
    assembly['status']='PASS' if ss.isValid() and len(ss.Solids)==len(phys) and assembly['relative_volume_difference']<1e-6 else 'FAIL'
    reference_rows=[]
    for p in manifest['references']:
        path=ROOT/p['assembly_stl'];mesh=Mesh.Mesh(str(path));source=doc.getObject(p['object_name']).Shape
        bd=max(abs(a-b) for a,b in zip(bbox(mesh),bbox(source)));vd=abs(mesh.Volume-source.Volume)/source.Volume
        rr={'id':p['id'],'path':p['assembly_stl'],'sha256':sha(path),'triangles':mesh.CountFacets,'components':mesh.countComponents(),'maximum_bbox_difference_mm':bd,'relative_volume_difference':vd,'status':'PASS' if bd<.031 and vd<.02 else 'FAIL','scope':'Reference envelope readback only; intentionally compound wires/hoses are not printable components and do not require one connected solid.'}
        reference_rows.append(rr)
        if rr['status']!='PASS':failures.append(p['id'])
    result={'status':'PASS' if not failures and assembly['status']=='PASS' else 'FAIL','runtime':App.Version(),'occ':Part.OCC_VERSION,'native_master_sha256':sha(ROOT/'BR_Ferry_Van_R01.FCStd'),'parts':rows,'reference_meshes':reference_rows,'assembly_step':assembly,'failures':failures,'seconds':time.time()-started,'limits':'BBox and volume comparison plus manifold/orientation/self-intersection/connectivity checks. Requested meshing deflection is not an independently measured complete surface-error bound. Physical printing/running NOT RUN.'}
    (ROOT/'records/export_validation.json').write_text(json.dumps(result,indent=2));print('EXPORT_VALIDATION',result['status'],flush=True)
    return 0 if result['status']=='PASS' else 1
if __name__=='__main__':
    rc=main();sys.stdout.flush();sys.stderr.flush();os._exit(rc)
