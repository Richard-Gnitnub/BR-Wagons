"""Verify the final STEP against the independently validated native release.

This does not reopen or recompute the full feature document. It requires a
passing native report whose SHA256 matches the actual FCStd, then reimports
the STEP and applies the original solid-count and total-volume gate.

Run: /usr/bin/python3 source/verify_step.py
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--native',type=Path,default=ROOT/'VBB_R02.FCStd')
    ap.add_argument('--step',type=Path,default=ROOT/'exports/VBB_R02_assembled.step')
    ap.add_argument('--native-report',type=Path,default=ROOT/'evidence/independent_validation.json')
    ap.add_argument('--out',type=Path,default=ROOT/'evidence/STEP_validation.json')
    args=ap.parse_args()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    report={'native_file':str(args.native.resolve()),'step_file':str(args.step.resolve()),
            'native_report':str(args.native_report.resolve()),'status':'RUNNING','checks':[],
            'method':'Reimport final STEP in stock FreeCAD; compare with actual component volumes from the hash-matched independent native validation. No native document recompute or mutation.'}
    started=time.monotonic()
    def save():args.out.write_text(json.dumps(report,indent=2)+'\n')
    def check(name,passed,**facts):
        report['checks'].append({'name':name,'passed':bool(passed),**facts})
        print(json.dumps(report['checks'][-1]),flush=True);save()
    try:
        native=json.loads(args.native_report.read_text())
        report['native_sha256']=sha(args.native)
        report['step_sha256']=sha(args.step)
        matched=native['sha256']==report['native_sha256'] and native.get('source_file_unchanged') is True
        check('STEP comparison uses a passing hash-matched native report',matched and native['status']=='PASS',
              native_report_status=native['status'],native_report_sha256=native['sha256'])
        if not matched or native['status']!='PASS':
            raise RuntimeError('Native validation does not match the current passing release; do not compare stale volumes.')
        coupons=set(native.get('coupon_ids',[]))
        expected_parts={k:v for k,v in native['parts'].items() if k not in coupons}
        expected_volume=sum(p['volume_mm3'] for p in expected_parts.values())
        sys.path.insert(0,'/usr/lib/freecad-python3/lib')
        import FreeCAD
        import Part
        shape=Part.read(str(args.step))
        report['runtime']=FreeCAD.Version()
        report['occ']=Part.OCC_VERSION
        b=shape.optimalBoundingBox()
        report['step_metrics']={'valid':shape.isValid(),'solids':len(shape.Solids),
                                'volume_mm3':shape.Volume,'bbox':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}
        tolerance=max(.01,expected_volume*1e-6)
        check('STEP reimport preserves solids and volume',
              shape.isValid() and len(shape.Solids)==len(expected_parts) and abs(shape.Volume-expected_volume)<tolerance,
              expected_solids=len(expected_parts),measured_solids=len(shape.Solids),
              native_volume_mm3=expected_volume,step_volume_mm3=shape.Volume,
              difference_mm3=shape.Volume-expected_volume,tolerance_mm3=tolerance)
        check('native and STEP files remained unchanged during verification',
              sha(args.native)==report['native_sha256'] and sha(args.step)==report['step_sha256'])
        report['status']='PASS' if all(c['passed'] for c in report['checks']) else 'FAIL'
    except Exception:
        report['status']='ERROR';report['exception']=traceback.format_exc()
        print(report['exception'],flush=True)
    finally:
        report['elapsed_seconds']=time.monotonic()-started;save()
    print('STEP_VERIFICATION',report['status'],str(args.out),flush=True)
    return 0 if report['status']=='PASS' else 1

if __name__=='__main__':
    raise SystemExit(main())
