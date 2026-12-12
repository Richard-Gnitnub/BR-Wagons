#!/usr/bin/env python3
"""Apply the diagnosed R02 hidden hinge-bore overlap correction natively.

The current source module already incorporates this expression for clean
rebuilds. This one-time bridge updates the existing source/master, preserves
the pre-fix files, and proves the visible outer solid is unchanged.
"""
import hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.extend(['/usr/lib/freecad/lib','/usr/lib/freecad/Mod'])
import FreeCAD as A,Part
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
mf=json.loads((ROOT/'build_manifest.json').read_text());bm=json.loads((ROOT/'source/oca_t05_manifest.json').read_text())
old_report=ROOT/'verification_native_independent.json'
archive_report=ROOT/'evidence/Native_PreHingeFix_R02.json'
if not archive_report.exists():shutil.copy2(old_report,archive_report)
report={'model':mf['model'],'reason':'Three closed microscopic clearance voids inside each non-working hinge set; add native 0.01 mm radial pin/bore overlap without changing visible eye/pin exterior.',
        'previous_native_validation':{'file':str(archive_report.relative_to(ROOT)),'sha256':sha(archive_report)},
        'expression_before':'Parameters.BodyHingePinDiameter / 2 + 0.02 mm',
        'expression_after':'Parameters.BodyHingePinDiameter / 2 - 0.01 mm','files':[]}
door_names=bm['door_parts']
for relative,prior_name,names in [
    ('source/OCA_T05_Side_Corrected_R02.FCStd','source/OCA_T05_R02_PreHingeFix.FCStd',bm['printed_parts']+bm['reference_parts']),
    (mf['native_file'],'source/Bass_ZDA_R02_PreHingeFix.FCStd',mf['printed_parts']+mf['reference_parts'])]:
    path=ROOT/relative;before_sha=sha(path);prior=ROOT/prior_name
    if prior.exists() and sha(prior)!=before_sha:raise RuntimeError('Pre-fix archive already exists with another hash')
    if not prior.exists():shutil.copy2(path,prior)
    d=A.openDocument(str(path));before={n:d.getObject(n).Shape for n in names}
    changed=[]
    for base in ['BodyDoorRightB','BodyDoorRightC']:
        for i in range(1,4):
            n=base+'Rib'+str(i)+'HingeEyeBore';o=d.getObject(n)
            existing=dict(o.ExpressionEngine).get('Radius')
            if existing!=report['expression_before']:raise RuntimeError(n+': unexpected original radius expression '+str(existing))
            o.setExpression('Radius',report['expression_after']);changed.append(n)
    d.recompute();parts=[]
    for n in names:
        old=before[n];new=d.getObject(n).Shape
        if n in door_names:
            shells=[Part.makeSolid(s) for s in old.Shells]
            outer=max(shells,key=lambda s:abs(s.Volume))
            difference=[outer.cut(new).Volume,new.cut(outer).Volume]
            bounds_change=max(abs(getattr(old.BoundBox,k)-getattr(new.BoundBox,k)) for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax'])
            passed=new.isValid() and len(new.Solids)==1 and len(new.Shells)==1 and max(abs(x) for x in difference)<1e-7 and bounds_change<1e-7
            entry={'name':n,'intended_changed':True,'old_shells':len(old.Shells),'new_shells':len(new.Shells),
                   'old_volume_mm3':old.Volume,'new_volume_mm3':new.Volume,'filled_enclosed_void_volume_mm3':new.Volume-old.Volume,
                   'old_outer_solid_vs_new_symmetric_difference_mm3':difference,'maximum_bound_change_mm':bounds_change,'status':'PASS' if passed else 'FAIL'}
        else:
            same=old.isSame(new);difference=[0.,0.] if same else [old.cut(new).Volume,new.cut(old).Volume]
            passed=new.isValid() and max(abs(x) for x in difference)<1e-8 and abs(new.Volume-old.Volume)<1e-6
            entry={'name':n,'intended_changed':False,'same_native_shape_identity':same,'symmetric_difference_mm3':difference,'status':'PASS' if passed else 'FAIL'}
        parts.append(entry)
        if not passed:raise RuntimeError('Hinge correction invariant failed: '+json.dumps(entry))
    d.recompute();d.save();A.closeDocument(d.Name)
    report['files'].append({'file':relative,'before_sha256':before_sha,'after_sha256':sha(path),'prior_copy':prior_name,
                            'changed_radius_expressions':changed,'parts':parts})
    print('HINGE_NATIVE_CORRECTION_PASS',relative,'doors',len(door_names),flush=True)
mf['source_sha256']=sha(ROOT/mf['source_file'])
(ROOT/'build_manifest.json').write_text(json.dumps(mf,indent=2)+'\n')
report['status']='PASS';report['side_module_sha256']=sha(ROOT/'source/oca_rebuild/t05_body_module.py')
(ROOT/'native_hinge_correction.json').write_text(json.dumps(report,indent=2)+'\n')
print('HINGE_CORRECTION_COMPLETE',flush=True)
