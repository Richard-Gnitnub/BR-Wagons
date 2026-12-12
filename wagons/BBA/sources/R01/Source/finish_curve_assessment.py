#!/usr/bin/env python3
"""Finish checkpointed curve checks in a fresh FreeCAD process.

The saved checkpoint contains the actually measured 35 native yaw states,
coupling sweeps, service probes and wheel/disc clearances. This second process
checks its input hashes, then adds native buffer comparisons. It exists to keep
two substantial document trees out of the sweep process's accumulated kernel
memory. No native geometry is rebuilt, repaired or saved.
"""
import argparse,json,sys,traceback
import time as curve_clock
from pathlib import Path
try:import FreeCAD as App
except ImportError:
    sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib']
    import FreeCAD as App
import Part
from curve_assessment import sha256,value,kinematics,pair_assessment


def finish(project,checked_master,checked_manifest,donor,checkpoint_path=None,donor_geometry=None,executed_source=None):
    root=Path(project).resolve();master=Path(checked_master).resolve();manifest=Path(checked_manifest).resolve()
    frozen=root/'verification_inputs'/'curve_checked'
    checkpoint_path=Path(checkpoint_path) if checkpoint_path else frozen/'curve_assessment_checkpoint.json'
    checked=json.loads(checkpoint_path.read_text())
    if sha256(master)!=checked['master_sha256'] or sha256(manifest)!=checked['manifest_sha256']:
        raise RuntimeError('Frozen checked native or manifest does not match measured checkpoint')
    source_path=Path(executed_source) if executed_source else frozen/'curve_assessment_executed.py'
    if sha256(source_path)!=checked['source_sha256']:
        raise RuntimeError('Curve calculation source changed since checkpoint; assess before accepting its results')
    sweeps=checked['native_bogie_sweep'];coupling=checked['native_coupling_swing']
    service=checked['retention_and_service_access'];interfaces=checked['wheel_bearing_and_nem_interfaces']
    if len(sweeps)!=35 or len(coupling)!=10 or len(service)!=2:
        raise RuntimeError('This release expects35 completed yaw states,10 coupling states and two service checks')
    d=App.openDocument(str(master));d.recompute();p=d.Parameters
    print('Opened checked BBA snapshot',flush=True)
    span,length=value(p,'BogieCentres'),value(p,'LengthOverBuffers');radii=[600.,900.,1200.]
    analytic=[kinematics(r,span,length,value(p,'FrameLength'),value(p,'ExtremeWidth'),value(p,'BogieWheelbase')) for r in radii]
    model=dict(name='BR BBA R01',span=span,length=length,buffer_spacing=value(p,'BufferSpacing'),buffer_radius=value(p,'BufferHeadDiameter')/2)
    bba_front=[d.getObject('BufferAssemblyB'+s).Shape.copy() for s in ['L','R']]
    bba_rear=[d.getObject('BufferAssemblyA'+s).Shape.copy() for s in ['L','R']]
    cache=Path(donor_geometry) if donor_geometry else root/'records'/'vba_curve_reference'
    meta=json.loads((cache/'reference.json').read_text())
    donor_path=Path(donor).resolve() if donor else None
    donor_hash=sha256(donor_path) if donor_path else meta['source_sha256']
    if meta['source_sha256']!=donor_hash:raise RuntimeError('Donor geometry cache does not match accepted native donor hash')
    buffers={}
    for item in meta['parts']:
        path=cache/item['file']
        if sha256(path)!=item['sha256']:raise RuntimeError('Donor BREP extract checksum changed')
        shape=Part.Shape();shape.read(str(path));buffers[item['suffix']]=shape
    peer=meta['model']
    donor_record=dict(status='PASS',file=str(donor_path) if donor_path else meta['source'],sha256=donor_hash,measured_dimensions=peer,
                      coupling_interface=meta['coupling_interface'],native_reference_extract=str(cache.relative_to(root)),
                      source_native_live_check='PASS' if donor_path else 'NOT RUN: native donor not supplied; checksum-verified reference extract used',
                      preserved=(donor_hash==sha256(donor_path)) if donor_path else meta['preserved'],
                      preservation_scope='Current supplied native file' if donor_path else 'Recorded original extraction; current source file not re-read')
    print('Measured VBA',peer,flush=True)
    scenarios=[]
    for partner,rear in [(model,bba_rear),(peer,[buffers['AL'],buffers['AR']])]:
        for radius in radii:
            scenarios.append(pair_assessment(radius,[model,partner],[bba_front,rear],App))
            for station in [-50.,0.,50.]:
                scenarios.append(pair_assessment(radius,[model,partner],[bba_front,rear],App,True,station))
            print('Buffer comparison %s R%.0f complete' % (partner['name'],radius),flush=True)
    status='FAIL' if any(s['status']=='FAIL' for s in sweeps+coupling+service+interfaces['wheel_to_stationary_disc']) else 'PASS'
    def package_path(path):
        try:return str(Path(path).resolve().relative_to(root))
        except ValueError:return str(Path(path).resolve())
    equivalence_path=root/'records'/'curve_scope_equivalence.json'
    final_scope=dict(status='NOT RUN',reason='No current final-master equivalence record found')
    if equivalence_path.exists():
        equivalence=json.loads(equivalence_path.read_text())
        final_path=root/'BR_BBA_R01.FCStd'
        if equivalence['checked_master_sha256']==checked['master_sha256'] and final_path.exists() and sha256(final_path)==equivalence['final_master_sha256']:
            final_scope=dict(status=equivalence['status'],file='BR_BBA_R01.FCStd',sha256=equivalence['final_master_sha256'],
                             evidence='records/curve_scope_equivalence.json',evidence_sha256=sha256(equivalence_path),
                             method=equivalence.get('method','Complete moving/buffer native solids and fixed body material within conservative swept envelopes equivalent to the checked input'))
    report=dict(schema='BBA-R01-native-curve-assessment-1',status=status,
                created_utc=curve_clock.strftime('%Y-%m-%dT%H:%M:%SZ',curve_clock.gmtime()),
                master=package_path(master),master_sha256=sha256(master),manifest=package_path(manifest),manifest_sha256=sha256(manifest),
                source_sha256=checked['source_sha256'],executed_clearance_source=package_path(source_path),finishing_source_sha256=sha256(__file__),
                freecad_version=App.Version(),
                execution=dict(mode='Two FreeCAD processes, measured checkpoint followed by fresh native buffer comparison',
                               checkpoint=package_path(checkpoint_path),checkpoint_sha256=sha256(checkpoint_path),
                               checked_snapshot='Exact saved native input used for the measured sweep; a later master revision requires its own explicit scope or targeted-amendment assessment'),
                status_scope='Bogie-to-body, coupling-arm swing, wheel/disc and service tool clearance. Buffer-pair scenario statuses are independent; no physical running acceptance implied.',
                physical_running='NOT RUN',physical_wheel_profile_fit='NOT RUN',physical_coupling_retention='NOT RUN',
                methods=dict(native_bogie_body_sweep='Actual saved App::Link solids; placement-only native shape copies about saved pivots; exact native common-volume threshold1e-5 mm3; finite35-state sweep',
                             ordinary_parameter_recompute='Saved model opened and recomputed; yaw placement copies leave spreadsheet unchanged. Parameter mutation/recompute verified separately.',
                             curve_pairs='Exact circular/reverse-track support chords; scenario face-centre gaps; conservative disk projection plus actual saved buffer solids',
                             track_path_assumption='Pivots follow nominal track centreline. Finite2 m bogie-wheelbase chord offset is0.144/0.096/0.072 mm forR600/900/1200, yaw correction<0.002 degree. +/-7 degree native sweep covers correctedR600 yaw. No conicity, wheel/rail creep, suspension or running-force calculation.',
                             sweep_step_degrees=checked['sweep_step'],samples=len(sweeps),
                             limits='Finite samples; no track twist, turnout flangeways, printed shrinkage, spring response, coupling slack or dynamics. Buffer PASS applies only to its declared gap and curve scenario.'),
                analytic_geometry=analytic,native_bogie_sweep=sweeps,native_coupling_swing=coupling,
                retention_and_service_access=service,wheel_bearing_and_nem_interfaces=interfaces,
                buffer_pair_scenarios=scenarios,donor_comparison=donor_record,final_delivery_scope_validation=final_scope,
                delivered_master_preserved=dict(status='PASS',scope='Frozen checked snapshot preserved',before_sha256=checked['master_sha256'],after_sha256=sha256(master)))
    path=root/'records'/'curve_clearance_assessment.json';path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('Saved '+str(path),flush=True)
    App.closeDocument(d.Name)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--project',default=str(Path(__file__).resolve().parents[1]));p.add_argument('--checked-master');p.add_argument('--checked-manifest');p.add_argument('--vba-donor');p.add_argument('--checkpoint');p.add_argument('--donor-geometry');p.add_argument('--executed-source')
    a=p.parse_args()
    frozen=Path(a.project).resolve()/'verification_inputs'/'curve_checked'
    try:
        r=finish(a.project,a.checked_master or frozen/'BR_BBA_R01_curve_checked.FCStd',a.checked_manifest or frozen/'component_manifest.json',a.vba_donor,a.checkpoint,a.donor_geometry,a.executed_source)
        print(json.dumps(dict(status=r['status'],scenarios=len(r['buffer_pair_scenarios'])),indent=2),flush=True)
    except BaseException:
        print(traceback.format_exc(),flush=True)
        raise
