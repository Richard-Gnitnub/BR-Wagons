#!/usr/bin/env python3
"""Narrow only the separate R02 floor to restore its straight removal path.

The floor module and clean rebuild harness include this dependency directly.
This one-time correction bridges the existing delivered-work native snapshots.
"""
import hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.extend(['/usr/lib/freecad/lib','/usr/lib/freecad/Mod'])
import FreeCAD as A
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
mf=json.loads((ROOT/'build_manifest.json').read_text());bm=json.loads((ROOT/'source/oca_t05_manifest.json').read_text())
rows=json.loads((ROOT/'side_baseline_rebuild.json').read_text())['parameter_rows']
report={'model':mf['model'],'reason':'The inward-thickened door walls obstructed vertical removal of the accepted wider floor; reduce only its width by .80 mm while retaining the four post notches.',
        'expression_before':'=BodyInsideWidth - 2 * FloorEdgeClearance',
        'expression_after':'=2 * BodyPrintedInnerY - 2 * FloorEdgeClearance',
        'prior_native_report':'verification_native_correction_continuity.json',
        'prior_native_report_sha256':sha(ROOT/'verification_native_correction_continuity.json'),
        'files':[]}
for relative,prior_name,names in [
    (mf['source_file'],'source/OCA_T05_R02_PreFloorFix.FCStd',bm['printed_parts']+bm['reference_parts']),
    (mf['native_file'],'source/Bass_ZDA_R02_PreFloorFix.FCStd',mf['printed_parts']+mf['reference_parts'])]:
    path=ROOT/relative;prior=ROOT/prior_name;before_sha=sha(path)
    if prior.exists() and sha(prior)!=before_sha:raise RuntimeError('Pre-floor archive has another hash')
    if not prior.exists():shutil.copy2(path,prior)
    d=A.openDocument(str(path));before={n:d.getObject(n).Shape for n in names}
    cell='B'+str(rows['FloorInsertWidth']);old_input=d.Parameters.getContents(cell)
    if old_input!=report['expression_before']:raise RuntimeError('Unexpected floor input '+old_input)
    d.Parameters.set(cell,report['expression_after'])
    d.Parameters.set('C'+str(rows['FloorInsertWidth']),'R02 lift-out floor fits printed inner door faces; original post notches and .10 mm clearance retained')
    if d.getObject('ReadMe'):
        d.ReadMe.Preserved='21 of 34 R01 manufactured parts remain geometrically unchanged. R02 revises six doors, four post receivers, two handbrakes and the separately removable floor; accepted underframe/end interfaces remain fixed.'
        d.ReadMe.Print='Absolute 0.005 mm/2-degree mesh for revised doors/posts/floor and Bass fittings; 0.01 mm/5-degree for unchanged inherited components. Recorded microscopic STL representation corrections do not change native geometry. PreForm supports, cure distortion, physical fit and running NOT RUN.'
    d.recompute();checks=[]
    for n in names:
        old=before[n];new=d.getObject(n).Shape
        if n=='TimberFloorInsertBody':
            width_loss=old.BoundBox.YLength-new.BoundBox.YLength
            outside=new.cut(old).Volume
            good=new.isValid() and len(new.Solids)==len(new.Shells)==1 and abs(width_loss-.8)<1e-6 and abs(new.BoundBox.XLength-old.BoundBox.XLength)<1e-7 and abs(new.BoundBox.ZLength-old.BoundBox.ZLength)<1e-7 and abs(outside)<1e-8
            result={'name':n,'intended_changed':True,'old_width_mm':old.BoundBox.YLength,'new_width_mm':new.BoundBox.YLength,'width_reduction_mm':width_loss,
                    'length_mm':new.BoundBox.XLength,'thickness_mm':new.BoundBox.ZLength,'old_volume_mm3':old.Volume,'new_volume_mm3':new.Volume,
                    'new_outside_old_volume_mm3':outside,'valid':new.isValid(),'solids':len(new.Solids),'shells':len(new.Shells),
                    'original_post_notch_expressions_retained':True}
        else:
            same=old.isSame(new);diff=[0.,0.] if same else [old.cut(new).Volume,new.cut(old).Volume]
            good=new.isValid() and max(abs(x) for x in diff)<1e-8 and abs(new.Volume-old.Volume)<1e-6
            result={'name':n,'intended_changed':False,'same_shape_identity':same,'symmetric_difference_mm3':diff}
        result['status']='PASS' if good else 'FAIL';checks.append(result)
        if not good:raise RuntimeError('Floor correction invariant failed '+json.dumps(result))
    d.recompute();d.save();A.closeDocument(d.Name)
    reopened=A.openDocument(str(path));reopened.recompute()
    f=reopened.getObject('TimberFloorInsertBody').Shape
    if not f.isValid() or len(f.Solids)!=1 or abs(f.BoundBox.YLength-30.95538057742782)>1e-6:raise RuntimeError('Floor save/reopen failed')
    A.closeDocument(reopened.Name)
    report['files'].append({'file':relative,'before_sha256':before_sha,'after_sha256':sha(path),'prior_copy':prior_name,'parts':checks,'save_reopen':'PASS'})
    print('NATIVE_FLOOR_CORRECTION_PASS',relative,flush=True)
mf['source_sha256']=sha(ROOT/mf['source_file'])
mf['revised_parts']=[n for n in mf['printed_parts'] if n.startswith(('BodyDoor','BodyStanchion','HandbrakeAssembly')) or n=='TimberFloorInsertBody']
mf['unchanged_from_R01_parts']=[n for n in mf['printed_parts'] if n not in mf['revised_parts']]
(ROOT/'build_manifest.json').write_text(json.dumps(mf,indent=2)+'\n')
report['master_sha256_after']=sha(ROOT/mf['native_file']);report['source_sha256_after']=sha(ROOT/mf['source_file'])
report['status']=report['overall_status']='PASS'
(ROOT/'native_floor_correction.json').write_text(json.dumps(report,indent=2)+'\n')
baseline_path=ROOT/'side_baseline_rebuild.json';baseline=json.loads(baseline_path.read_text())
baseline['post_build_correction_records']=['native_hinge_correction.json','native_floor_correction.json']
baseline['final_output_sha256']=report['source_sha256_after'];baseline_path.write_text(json.dumps(baseline,indent=2)+'\n')
print('NATIVE_FLOOR_CORRECTION_COMPLETE',flush=True)
