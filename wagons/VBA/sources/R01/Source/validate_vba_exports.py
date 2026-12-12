"""Independently reopen VBA R01 native, STEP, STL and geometry-only 3MF files.

Run with FreeCAD's Python environment, for example:
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vba_exports.py

Readers are stock FreeCAD Part/Mesh plus Python's ZIP/XML reader. The validator
never calls the model builder, exporter or layout writer, and never repairs or
changes geometry. Print supports, machine preparation and physical trials are
outside this digital exchange check and remain NOT RUN.
"""
from pathlib import Path
import argparse,hashlib,itertools,json,math,os,sys,time,traceback,zipfile
import xml.etree.ElementTree as ET
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1]
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bounds(b):
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]


def max_error(a,b):
    return max(abs(x-y) for x,y in zip(a,b))


def mesh_record(path):
    m=Mesh.Mesh(str(path))
    points,faces=m.Topology
    centre=m.BoundBox.Center
    p=[(v[0]-centre.x,v[1]-centre.y,v[2]-centre.z) for v in points]
    def volume_term(f):
        a,b,c=(p[i] for i in f)
        return a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0])
    volume=math.fsum(volume_term(f) for f in faces)/6
    return m,{'file':str(path.relative_to(ROOT)),'sha256':digest(path),
        'triangles':m.CountFacets,'solid':m.isSolid(),'components':m.countComponents(),
        'non_manifold':m.hasNonManifolds(),'inconsistent_orientation':m.hasNonUniformOrientedFacets(),
        'corrupted_facets':m.hasCorruptedFacets(),'signed_volume_mm3':volume,
        'freecad_mesh_volume_mm3':m.Volume,'bbox_mm':bounds(m.BoundBox),
        'volume_method':'Centred signed tetrahedral sum, Python double precision and math.fsum',
        'self_intersection_check':'NOT RUN by this exchange validator; not implied by manifold checks.'}


def mesh_ok(r):
    return r['solid'] and r['signed_volume_mm3']>0 and not any(r[k] for k in ('non_manifold','inconsistent_orientation','corrupted_facets'))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report',type=Path,default=ROOT/'records/independent_exports.json')
    ap.add_argument('--skip-3mf',action='store_true')
    args=ap.parse_args()
    manifest_path=ROOT/'records/build_manifest.json';master=ROOT/'VBA_R01.FCStd'
    manifest=json.loads(manifest_path.read_text())
    if manifest.get('exports_pending'):raise RuntimeError('Exports are still pending; validate the completed files.')
    report={'schema':'VBA-export-verification-1','started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        'manifest_sha256':digest(manifest_path),'master_sha256':digest(master),'validator_sha256':digest(Path(__file__)),
        'reader':'Stock FreeCAD Part/Mesh and independent standard-library ZIP/XML','runtime':App.Version(),'occ':Part.OCC_VERSION,
        'native_reference':[],'step':{},'stls':[],'three_mf':[],'errors':[],
        'scope':'Direct native read; actual STEP/STL/3MF files reopened and compared. Geometry-only 3MF is not a slicer project.',
        'slicer_support_and_layer_review':'NOT RUN','physical_print_assembly_running':'NOT RUN'}
    def save():
        report['status']='FAIL' if report['errors'] else 'PASS'
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2))
    d=None
    try:
        d=App.openDocument(str(master));d.recompute();native={}
        for row in manifest['parts']:
            obj=d.getObject(row['object_name'])
            if obj is None:raise RuntimeError('Native object missing: '+row['object_name'])
            sh=obj.Shape.copy();b=bounds(sh.optimalBoundingBox())
            record={'id':row['id'],'object_name':obj.Name,'valid':sh.isValid(),'solids':len(sh.Solids),'volume_mm3':sh.Volume,
                'bbox_mm':b,'manifest_volume_delta_mm3':sh.Volume-row['volume_mm3'],'manifest_bbox_error_mm':max_error(b,row['bbox'])}
            record['status']='PASS' if record['valid'] and record['solids']==1 and abs(record['manifest_volume_delta_mm3'])<1e-6 and record['manifest_bbox_error_mm']<1e-6 else 'FAIL'
            if record['status']=='FAIL':report['errors'].append({'id':row['id'],'reason':'Fresh native read does not agree with export manifest.'})
            report['native_reference'].append(record);native[row['id']]=sh
        save()
        # STEP is checked first so neutral-format faults can be corrected early.
        step_path=ROOT/'exports/VBA_R01_Assembly.step';print('STEP',flush=True)
        step=Part.read(str(step_path));solids=list(step.Solids)
        physical=[r for r in manifest['parts'] if not r.get('coupon')]
        expected_box=[min(native[r['id']].optimalBoundingBox().__getattribute__(k) for r in physical) for k in ('XMin','YMin','ZMin')]+[max(native[r['id']].optimalBoundingBox().__getattribute__(k) for r in physical) for k in ('XMax','YMax','ZMax')]
        actual_box=bounds(step.optimalBoundingBox());matches=[];remaining=set(range(len(solids)))
        for row in physical:
            source=native[row['id']];source_box=bounds(source.optimalBoundingBox())
            def cost(i):return max_error(bounds(solids[i].optimalBoundingBox()),source_box)+abs(solids[i].Volume-source.Volume)/max(1,source.Volume)
            if not remaining:
                matches.append({'id':row['id'],'status':'FAIL','reason':'Missing STEP solid'});continue
            i=min(remaining,key=cost);remaining.remove(i);shape=solids[i]
            delta=shape.Volume-source.Volume;tolerance=max(.001,abs(source.Volume)*1e-5)
            error=max_error(bounds(shape.optimalBoundingBox()),source_box)
            matches.append({'id':row['id'],'step_solid_index':i,'native_volume_mm3':source.Volume,'step_volume_mm3':shape.Volume,
                'volume_delta_mm3':delta,'volume_tolerance_mm3':tolerance,'bbox_error_mm':error,'valid':shape.isValid(),
                'status':'PASS' if shape.isValid() and abs(delta)<=tolerance and error<=1e-5 else 'FAIL'})
        step_good=step.isValid() and len(solids)==len(physical) and max_error(actual_box,expected_box)<=1e-5 and all(x['status']=='PASS' for x in matches)
        report['step']={'file':str(step_path.relative_to(ROOT)),'sha256':digest(step_path),'valid':step.isValid(),
            'solids':len(solids),'expected_solids':len(physical),'bbox_mm':actual_box,'expected_bbox_mm':expected_box,
            'native_total_volume_mm3':sum(native[r['id']].Volume for r in physical),'step_total_volume_mm3':step.Volume,
            'component_matches':matches,'component_match_method':'One-to-one nearest placed bounds plus relative volume; each match checked independently.',
            'bbox_tolerance_mm':1e-5,'volume_tolerance':'Larger of 0.001 mm3 and 0.001 percent of native solid volume; allows OCC mass-integration changes on curved trimmed faces.',
            'units':'Millimetres, independently checked against native placed bounds.','status':'PASS' if step_good else 'FAIL'}
        if not step_good:report['errors'].append({'file':str(step_path.relative_to(ROOT)),'reason':'STEP readback validity, separated solids, placement or volume differs from native source.'})
        save();print('STEP_RESULT',report['step']['status'],flush=True)
        for row in manifest['parts']:
            path=ROOT/row['stl'];print('STL',row['id'],flush=True)
            mesh,record=mesh_record(path)
            source=native[row['id']].copy();rot=row.get('print_rotation_axis_angle')
            if rot:source.rotate(App.Vector(),App.Vector(*rot[:3]),rot[3])
            source.translate(App.Vector(*row['print_translation']));target=bounds(source.optimalBoundingBox())
            delta=record['signed_volume_mm3']-source.Volume
            tolerance=row['meshing']['linear_mm']+2e-5
            record.update(id=row['id'],native_volume_mm3=source.Volume,volume_error_mm3=delta,
                relative_volume_error=abs(delta)/source.Volume,expected_bbox_mm=target,
                max_bbox_error_mm=max_error(record['bbox_mm'],target),bbox_tolerance_mm=tolerance,
                mesh_settings=row['meshing'],units='STL has no unit field; numerical bounds match native millimetres.',
                orientation='Recorded rigid print transform applied directly to source; lower surface at Z=0.')
            okay=(mesh_ok(record) and record['components']==1 and record['triangles']==row['triangles'] and
                  record['relative_volume_error']<=.005 and record['max_bbox_error_mm']<=tolerance and abs(record['bbox_mm'][2])<=tolerance)
            record['status']='PASS' if okay else 'FAIL'
            if not okay:report['errors'].append({'id':row['id'],'file':str(path.relative_to(ROOT)),'reason':'STL mesh integrity, component, facets, millimetre bounds, orientation or volume check failed.'})
            report['stls'].append(record);del mesh;save()
        if not args.skip_3mf:
            groups=[('VBA_R01_Resin_Shells.3mf',[r for r in manifest['parts'] if r['id'].startswith(('01_','02_'))],[200,125]),
                ('VBA_R01_Resin_Details.3mf',[r for r in manifest['parts'] if r['process'].lower()=='resin' and not r['id'].startswith(('01_','02_'))],[200,125]),
                ('VBA_R01_FDM_Trial_Layout.3mf',[r for r in manifest['parts'] if r['process'].lower()=='fdm'],[256,256])]
            stlvol={r['id']:r['signed_volume_mm3'] for r in report['stls']}
            for filename,rows,bed in groups:
                path=ROOT/'exports/3mf'/filename;print('3MF',filename,flush=True)
                with zipfile.ZipFile(path) as archive:
                    document=ET.fromstring(archive.read('3D/3dmodel.model'))
                    unit=document.get('unit','micron');objects=document.findall('m:resources/m:object',NS);items=document.findall('m:build/m:item',NS)
                    names=[o.get('name') for o in objects];itemids=[o.get('objectid') for o in items]
                    objectids=[o.get('id') for o in objects]
                mesh,record=mesh_record(path);expected_vol=sum(stlvol[r['id']] for r in rows)
                expected_tri=sum(r['triangles'] for r in rows);b=record['bbox_mm']
                record.update(unit_field=unit,object_names=names,build_item_objectids=itemids,
                    expected_components=len(rows),expected_triangles=expected_tri,
                    expected_stl_volume_mm3=expected_vol,volume_delta_mm3=record['signed_volume_mm3']-expected_vol,
                    bed_mm=bed,scope='Geometry-only layout; no supports, slicer settings, material profile or toolpaths.')
                okay=(mesh_ok(record) and unit=='millimeter' and len(objects)==len(rows) and len(items)==len(rows) and
                    sorted(names)==sorted(r['id'] for r in rows) and sorted(itemids)==sorted(objectids) and
                    record['components']==len(rows) and record['triangles']==expected_tri and
                    abs(record['volume_delta_mm3'])<=max(.02,abs(expected_vol)*5e-5) and
                    min(b[:3])>=-1e-4 and b[3]<=bed[0]+1e-4 and b[4]<=bed[1]+1e-4)
                record['status']='PASS' if okay else 'FAIL'
                if not okay:report['errors'].append({'file':str(path.relative_to(ROOT)),'reason':'Actual 3MF reader/XML units, component separation, identities, volume, facets or plate bounds failed.'})
                report['three_mf'].append(record);del mesh;save()
        else:report['three_mf_status']='NOT RUN (--skip-3mf)'
    except Exception as exc:
        report['errors'].append({'exception':repr(exc),'traceback':traceback.format_exc()});print(traceback.format_exc(),flush=True)
    finally:
        if d is not None:App.closeDocument(d.Name)
    report['manifest_unchanged_during_check']=digest(manifest_path)==report['manifest_sha256']
    report['master_unchanged_during_check']=digest(master)==report['master_sha256']
    if not report['manifest_unchanged_during_check'] or not report['master_unchanged_during_check']:
        report['errors'].append({'reason':'Master or manifest changed during read-only verification; rerun against final release.'})
    report['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    save();print(report['status'],str(args.report),flush=True)
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    code=main();sys.stdout.flush();sys.stderr.flush();os._exit(code)
