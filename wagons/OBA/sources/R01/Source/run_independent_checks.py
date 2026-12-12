#!/usr/bin/env python3
"""Reproduce the separate native, exchange-file and regeneration checks.

Example from the project directory:
  python3 source/run_independent_checks.py --freecad-python /usr/bin/python3 \
      --mesh-python python3 --output-dir /tmp/OBA_independent_review

The FreeCAD interpreter needs stock FreeCAD/Part/Mesh/Sketcher/PartDesign,
NumPy and SciPy. The mesh interpreter needs lib3mf, NumPy and SciPy.
No dependency is installed automatically. The supplied master, build manifest,
donors and delivered exports are never written. Reports and temporary edited
native copies are placed in the explicitly selected, initially empty directory.
"""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess, sys, time

ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=ROOT)
    ap.add_argument('--freecad-python',default='/usr/bin/python3')
    ap.add_argument('--mesh-python',default='python3')
    ap.add_argument('--output-dir',type=Path,required=True)
    args=ap.parse_args();root=args.root.resolve();out=args.output_dir.resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('Choose an empty output directory; existing review evidence will not be overwritten.')
    out.mkdir(parents=True,exist_ok=True);start=time.time()
    native=root/'BR_OBA_R01.FCStd';manifest=root/'records/build_manifest.json';export_manifest=root/'records/export_manifest.json'
    inputs={str(p):sha(p) for p in (native,manifest,export_manifest)}
    checks=[]
    def run(name,command,report=None):
        log=out/(name+'.log');print('Running '+name,flush=True)
        with log.open('w') as stream:
            process=subprocess.run([str(c) for c in command],cwd=root,stdout=stream,stderr=subprocess.STDOUT,check=False)
        result={'name':name,'command':[str(c) for c in command],'returncode':process.returncode,'log':str(log),'log_sha256':sha(log)}
        if report is not None and Path(report).exists():
            data=json.loads(Path(report).read_text());result.update(report=str(report),report_sha256=sha(report),status=data.get('status','NOT RUN'))
        else:result['status']='PASS' if process.returncode==0 else 'FAIL'
        if process.returncode:result['status']='FAIL'
        checks.append(result);return result
    common=['--model',native,'--manifest',manifest]
    run('native_baseline',[args.freecad_python,root/'source/verify_new_oba.py',*common,'--phase','baseline','--report',out/'native_baseline.json'],out/'native_baseline.json')
    run('analytic_curves',[args.freecad_python,root/'source/verify_analytic_curves.py',*common,'--report',out/'analytic_curves.json'],out/'analytic_curves.json')
    run('parameter_edits',[args.freecad_python,root/'source/verify_new_oba.py',*common,'--phase','edits','--work',out/'edited_native','--report',out/'parameter_edits.json'],out/'parameter_edits.json')
    run('service_access',[args.freecad_python,root/'source/verify_service_access.py',*common,'--report',out/'service_access.json'],out/'service_access.json')
    fresh=out/'regenerated';source=fresh/'source';source.mkdir(parents=True)
    copied=[]
    for p in sorted((root/'source').glob('*.py')):
        shutil.copy2(p,source/p.name);copied.append({'file':p.name,'sha256':sha(p)})
    (out/'regeneration_source_hashes.json').write_text(json.dumps(copied,indent=2)+'\n')
    rebuilt=run('clean_regeneration',[args.freecad_python,source/'build_oba.py','--output-dir',fresh])
    if rebuilt['status']=='PASS':
        run('regeneration_comparison',[args.freecad_python,root/'source/verify_new_oba.py',*common,'--phase','compare','--fresh-model',fresh/'BR_OBA_R01.FCStd','--fresh-manifest',fresh/'records/build_manifest.json','--regeneration-log',out/'clean_regeneration.log','--report',out/'regeneration_comparison.json'],out/'regeneration_comparison.json')
    run('stl_step_readback',[args.freecad_python,root/'source/verify_exports_independent.py','--root',root,'--report',out/'stl_step_readback.json'],out/'stl_step_readback.json')
    run('strict_3mf_readback',[args.mesh_python,root/'source/verify_3mf_independent.py','--root',root,'--export-manifest',export_manifest,'--report',out/'strict_3mf_readback.json'],out/'strict_3mf_readback.json')
    preserved=inputs=={str(p):sha(p) for p in (native,manifest,export_manifest)}
    summary={'status':'PASS' if preserved and all(c['status']=='PASS' for c in checks) else 'FAIL','inputs_preserved':preserved,'input_hashes':inputs,'checks':checks,'seconds':time.time()-start,'physical_printing_fit_durability_transfers_running':'NOT RUN','global_mesh_self_intersection_and_continuous_motion_sweeps':'NOT RUN; other stated digital checks do not substitute for these.'}
    (out/'review_summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps({'status':summary['status'],'report':str(out/'review_summary.json')}),flush=True)
    return 0 if summary['status']=='PASS' else 1

if __name__=='__main__':sys.exit(main())
