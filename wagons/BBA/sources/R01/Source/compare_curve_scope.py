#!/usr/bin/env python3
"""Prove a later saved master retains the native geometry of a checked sweep.

The two files are opened sequentially, never saved. All moving bogie/coupling
solids and complete buffer solids must remain equivalent. Fixed body geometry
is compared inside conservative end envelopes covering every swept position,
buffer region and screwdriver approach. Changes outside those envelopes are
listed explicitly. This does not transfer unrelated native/export tests.
"""
import argparse,gc,hashlib,json,sys,tempfile,traceback
from pathlib import Path
try:
    import FreeCAD as App
except ImportError:
    sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib']
    import FreeCAD as App
import Part


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def quantity(sheet,key):
    obj=getattr(sheet,key);return float(obj.Value if hasattr(obj,'Value') else obj)


def bounds(b):
    return [b.XMin,b.XMax,b.YMin,b.YMax,b.ZMin,b.ZMax]


def record_shapes(master,manifest,folder):
    d=App.openDocument(str(master));d.recompute();p=d.Parameters
    data={};scalar={key:quantity(p,key) for key in ['BogieCentres','WheelDiameter','BogieWheelbase','PivotSeatZ','BogieYawA','BogieYawB','CouplingYawA','CouplingYawB','FrameLength','BufferProjection','BufferSpacing','BufferHeadDiameter','CouplingTop','CouplingFaceOffset']}
    # Wider than the actual +/-7 degree bogie and +/-15 degree coupling tests.
    # BBA pivots +/-73 mm, bogie width<34 mm, length<45 mm, height<=14.8 mm.
    # End extent120 mm includes the 108.137 mm buffers and socket mouths.
    # A 15.8 mm ceiling exceeds all bogie surfaces and driver/coupling envelopes.
    # Complete buffers are separately compared, including their higher edges.
    regions=[Part.makeBox(82,64,21,App.Vector(-120,-32,-5.2)),
             Part.makeBox(82,64,21,App.Vector(38,-32,-5.2))]
    region=Part.Compound(regions)
    for rec in json.loads(Path(manifest).read_text()):
        if rec.get('coupon'):continue
        for instance in rec['instances']:
            if instance['role']!='assembled':continue
            obj=d.getObject(instance['name']);shape=obj.Shape
            bb=shape.optimalBoundingBox()
            complete=bool(instance.get('bogie_end')) or rec['id'].startswith('CP01_') or rec['id'].startswith('BC01_Buffer_')
            if complete:
                scoped=shape
                mode='complete moving solid or buffer'
            elif (bb.XMax<-38 or bb.XMin>38) and bb.ZMin>15.8:
                scoped=Part.Shape();mode='outside swept height'
            elif bb.XMin>-38 and bb.XMax<38:
                scoped=Part.Shape();mode='outside end envelopes'
            elif bb.ZMin>15.8 or bb.ZMax<-5.2 or bb.YMin>32 or bb.YMax<-32:
                scoped=Part.Shape();mode='outside end envelopes'
            else:
                scoped=shape.common(region);mode='native clipping to conservative end envelopes'
            path=folder/(instance['name']+'.brep')
            if scoped.isNull() or scoped.Volume<1e-9:
                has_solid=False;scope_volume=0;scope_hash=None
            else:
                scoped.exportBrep(str(path));has_solid=True;scope_volume=scoped.Volume;scope_hash=digest(path)
            # Whole shape checksums distinguish genuine outside-scope changes.
            whole=shape.exportBrepToString()
            if isinstance(whole,str):whole=whole.encode('utf-8')
            data[instance['name']]=dict(part=rec['id'],mode=mode,bbox=bounds(bb),volume_mm3=shape.Volume,
                                       whole_geometry_sha256=hashlib.sha256(whole).hexdigest(),
                                       has_scope_solid=has_solid,scope_volume_mm3=scope_volume,
                                       scope_brep_sha256=scope_hash,path=str(path))
    App.closeDocument(d.Name);del d,p;gc.collect()
    return scalar,data


def compare(checked,final,checked_manifest,final_manifest,output):
    checked=Path(checked).resolve();final=Path(final).resolve()
    old_hash,new_hash=digest(checked),digest(final)
    with tempfile.TemporaryDirectory(prefix='bba_curve_scope_') as td:
        td=Path(td);(td/'old').mkdir();(td/'new').mkdir()
        old_params,old=record_shapes(checked,checked_manifest,td/'old')
        new_params,new=record_shapes(final,final_manifest,td/'new')
        rows=[];fail=[];outside=[]
        for key in sorted(set(old)|set(new)):
            if key not in old or key not in new:
                fail.append(dict(instance=key,reason='Assembled instance added or removed'));continue
            a,b=old[key],new[key]
            entry=dict(instance=key,part=a['part'],comparison=a['mode'],status='PASS')
            if a['has_scope_solid']!=b['has_scope_solid']:
                entry.update(status='FAIL',reason='Material entered or left swept envelope')
            elif not a['has_scope_solid']:
                entry['proof']='Both solids outside the conservative swept envelopes'
            elif a['scope_brep_sha256']==b['scope_brep_sha256']:
                entry['proof']='Native scoped BREP bytes identical'
            else:
                aa=Part.Shape();aa.read(a['path']);bb=Part.Shape();bb.read(b['path'])
                common=aa.common(bb);intersection=0 if common.isNull() else common.Volume
                va=max(0.0,aa.Volume-intersection);vb=max(0.0,bb.Volume-intersection)
                entry.update(proof='Exact native common-volume equivalence',
                             checked_only_volume_mm3=va,final_only_volume_mm3=vb)
                if max(va,vb)>1e-6:entry.update(status='FAIL',reason='Changed material within the conservative swept envelope')
            if a['whole_geometry_sha256']!=b['whole_geometry_sha256'] and entry['status']=='PASS':
                outside.append(dict(instance=key,part=a['part'],old_bounds_mm=a['bbox'],new_bounds_mm=b['bbox'],
                                    old_volume_mm3=a['volume_mm3'],new_volume_mm3=b['volume_mm3'],
                                    finding='Whole BREP differs; swept geometry remains equivalent by the stated comparison'))
            if entry['status']=='FAIL':fail.append(entry)
            rows.append(entry)
    changed_params={k:[old_params[k],new_params[k]] for k in old_params if abs(old_params[k]-new_params[k])>1e-9}
    def package_path(path):
        try:return str(Path(path).resolve().relative_to(final.parent))
        except ValueError:return str(Path(path).resolve())
    report=dict(schema='BBA-R01-curve-scope-equivalence-1',status='FAIL' if fail or changed_params else 'PASS',
                checked_master=package_path(checked),checked_master_sha256=old_hash,
                final_master=package_path(final),final_master_sha256=new_hash,
                checked_manifest=package_path(checked_manifest),final_manifest=package_path(final_manifest),
                checked_manifest_sha256=digest(checked_manifest),final_manifest_sha256=digest(final_manifest),
                method='Native moving/buffer solids compared completely; fixed body solids clipped to two conservative end envelopes. Identical BREP accepted directly; otherwise exact common volume verifies material equivalence to1e-6 mm3.',
                envelopes_mm=[[-120,-38,-32,32,-5.2,15.8],[38,120,-32,32,-5.2,15.8]],
                compared_parameters=old_params,changed_parameters=changed_params,
                compared_instances=len(rows),comparisons=rows,failures=fail,
                different_whole_brep_with_equivalent_sweep_scope=outside,
                source_files_preserved=old_hash==digest(checked) and new_hash==digest(final),
                physical_running='NOT RUN',
                scope='Links the previous native sweep to final-file participating geometry only; it does not replace final shape validity, export readback or physical trials.')
    Path(output).write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--project',default=str(Path(__file__).resolve().parents[1]));p.add_argument('--checked-master');p.add_argument('--final-master')
    p.add_argument('--checked-manifest');p.add_argument('--final-manifest');p.add_argument('--output')
    a=p.parse_args()
    root=Path(a.project).resolve();frozen=root/'verification_inputs'/'curve_checked'
    try:
        r=compare(a.checked_master or frozen/'BR_BBA_R01_curve_checked.FCStd',a.final_master or root/'BR_BBA_R01.FCStd',a.checked_manifest or frozen/'component_manifest.json',a.final_manifest or root/'records'/'component_manifest.json',a.output or root/'records'/'curve_scope_equivalence.json')
        print(json.dumps({k:r[k] for k in ['status','compared_instances','changed_parameters','source_files_preserved']},indent=2))
    except BaseException:
        traceback.print_exc(file=sys.__stderr__);sys.__stderr__.flush();raise
