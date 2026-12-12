"""Compare a clean native rebuild with the delivered VBA R01 definitions.

First regenerate from the packaged source into a separate directory:
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vba.py \
      --native-only --output-dir /absolute/path/to/fresh
Then compare without modifying either document:
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_regeneration.py \
      --fresh /absolute/path/to/fresh/VBA_R01.FCStd

This establishes geometric regeneration of the component definitions. It does
not claim byte-for-byte FCStd reproducibility, GUI metadata identity, fresh
export verification, or physical manufacture.
"""
from pathlib import Path
import argparse,hashlib,json,os,sys,time,traceback
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def box(shape):
    b=shape.optimalBoundingBox()
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fresh',required=True,type=Path)
    ap.add_argument('--master',type=Path,default=ROOT/'VBA_R01.FCStd')
    ap.add_argument('--report',type=Path,default=ROOT/'records/regeneration_verification.json')
    ap.add_argument('--expected-master-sha256')
    ap.add_argument('--build-log',type=Path)
    args=ap.parse_args();master=args.master.resolve();fresh=args.fresh.resolve()
    if master==fresh:raise ValueError('Fresh rebuild must be a separate file.')
    manifest_path=master.parent/'records/build_manifest.json'
    fresh_manifest_path=fresh.parent/'records/build_manifest.json'
    delivered=json.loads(manifest_path.read_text());rebuilt=json.loads(fresh_manifest_path.read_text())
    rows=delivered['parts']+delivered.get('references',[])
    freshrows={r['id']:r for r in rebuilt['parts']+rebuilt.get('references',[])}
    report={'schema':'VBA-regeneration-verification-1',
        'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        'scope':'Native geometry of every delivered source definition versus independently regenerated source; no binary reproducibility claim.',
        'master_file':str(master),'fresh_file':str(fresh),'master_sha256':sha(master),'fresh_sha256':sha(fresh),
        'master_manifest_sha256':sha(manifest_path),'fresh_manifest_sha256':sha(fresh_manifest_path),
        'validator_sha256':sha(Path(__file__)),
        'runtime':App.Version(),'occ':Part.OCC_VERSION,
        'build_invocation':'QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vba.py --native-only --output-dir '+str(fresh.parent),
        'verification_invocation':'QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_regeneration.py --fresh '+str(fresh),
        'fresh_build_scope':'Native-only regeneration from source; fresh exports were not requested or rechecked.',
        'definition_counts':{'physical':sum(not r.get('coupon') for r in delivered['parts']),
            'coupons':sum(bool(r.get('coupon')) for r in delivered['parts']),
            'references':len(delivered.get('references',[])),'total':len(rows)},
        'tolerances':{'bbox_mm':1e-7,'volume_absolute_mm3':1e-5,'volume_relative_fraction':1e-8,
            'symmetric_difference_absolute_mm3':1e-5,'symmetric_difference_relative_fraction':1e-8},
        'definitions':[],'errors':[]}
    if args.build_log:
        report['build_log']={'file':str(args.build_log.resolve()),'sha256':sha(args.build_log),'text':args.build_log.read_text()}
    if args.expected_master_sha256 and report['master_sha256']!=args.expected_master_sha256:
        report['errors'].append({'reason':'Master hash differs from explicitly frozen expected hash.','expected':args.expected_master_sha256})
    if set(freshrows)!=set(r['id'] for r in rows):
        report['errors'].append({'reason':'Fresh and delivered definition identity sets differ.'})
    def save(final=False):
        report['status']='FAIL' if report['errors'] else ('PASS' if final else 'RUNNING')
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2))
    docs=[]
    try:
        a=App.openDocument(str(master));docs.append(a);a.recompute()
        b=App.openDocument(str(fresh));docs.append(b);b.recompute()
        if a is b or Path(a.FileName).resolve()!=master or Path(b.FileName).resolve()!=fresh:
            raise RuntimeError('FreeCAD did not open the intended separate documents.')
        report['document_names']={'master':a.Name,'fresh':b.Name}
        report['object_errors']={key:[{'name':o.Name,'state':list(o.State)} for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State] for key,doc in [('master',a),('fresh',b)]}
        if any(report['object_errors'].values()):report['errors'].append({'reason':'Native object errors present.'})
        for row in rows:
            item={'id':row['id'],'role':'reference' if row.get('reference') else 'coupon' if row.get('coupon') else 'physical'}
            if row['id'] not in freshrows:
                item.update(status='FAIL',reason='Missing fresh definition');report['definitions'].append(item);save();continue
            other=freshrows[row['id']]
            left=a.getObject(row['object_name']);right=b.getObject(other['object_name'])
            if left is None or right is None:raise RuntimeError('Missing native source object for '+row['id'])
            s=left.Shape;t=right.Shape
            sb=box(s);tb=box(t);vd=t.Volume-s.Volume
            volume_tolerance=max(1e-5,abs(s.Volume)*1e-8)
            sym_tolerance=max(1e-5,abs(s.Volume)*1e-8)
            print('COMPARE',row['id'],flush=True)
            left_diff=s.cut(t);right_diff=t.cut(s)
            symmetric=abs(left_diff.Volume)+abs(right_diff.Volume)
            item.update(master_object=left.Name,fresh_object=right.Name,
                master_valid=s.isValid(),fresh_valid=t.isValid(),master_solids=len(s.Solids),fresh_solids=len(t.Solids),
                master_volume_mm3=s.Volume,fresh_volume_mm3=t.Volume,volume_delta_mm3=vd,volume_tolerance_mm3=volume_tolerance,
                master_bbox_mm=sb,fresh_bbox_mm=tb,max_bbox_delta_mm=max(abs(x-y) for x,y in zip(sb,tb)),
                master_minus_fresh_volume_mm3=left_diff.Volume,fresh_minus_master_volume_mm3=right_diff.Volume,
                symmetric_difference_mm3=symmetric,symmetric_difference_tolerance_mm3=sym_tolerance)
            item['status']='PASS' if (item['master_valid'] and item['fresh_valid'] and item['master_solids']==item['fresh_solids']==1
                and abs(vd)<=volume_tolerance and item['max_bbox_delta_mm']<=1e-7 and symmetric<=sym_tolerance) else 'FAIL'
            if item['status']=='FAIL':report['errors'].append({'id':row['id'],'reason':'Native rebuild comparison failed.'})
            report['definitions'].append(item);save()
    except Exception as exc:
        report['errors'].append({'exception':repr(exc),'traceback':traceback.format_exc()});print(traceback.format_exc(),flush=True)
    finally:
        for doc in reversed(docs):
            try:App.closeDocument(doc.Name)
            except Exception:pass
    report['master_unchanged']=sha(master)==report['master_sha256']
    report['fresh_unchanged']=sha(fresh)==report['fresh_sha256']
    report['manifests_unchanged']=sha(manifest_path)==report['master_manifest_sha256'] and sha(fresh_manifest_path)==report['fresh_manifest_sha256']
    if not all(report[k] for k in ('master_unchanged','fresh_unchanged','manifests_unchanged')):report['errors'].append({'reason':'An input changed during verification.'})
    if len(report['definitions'])!=len(rows):report['errors'].append({'reason':'Not all definitions were compared.'})
    report['summary']={'compared':len(report['definitions']),'passed':sum(x.get('status')=='PASS' for x in report['definitions']),
        'max_symmetric_difference_mm3':max((x.get('symmetric_difference_mm3',0) for x in report['definitions']),default=None),
        'max_volume_delta_mm3':max((abs(x.get('volume_delta_mm3',0)) for x in report['definitions']),default=None),
        'max_bbox_delta_mm':max((x.get('max_bbox_delta_mm',0) for x in report['definitions']),default=None)}
    report['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime());save(True)
    print(report['status'],json.dumps(report['summary']),flush=True)
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    code=main();sys.stdout.flush();sys.stderr.flush();os._exit(code)
