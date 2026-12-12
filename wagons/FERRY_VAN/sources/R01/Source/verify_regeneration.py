"""Build from copied sources in a fresh directory and compare native definitions.

Run with FreeCAD's Python: QT_QPA_PLATFORM=offscreen /usr/bin/python3
source/verify_regeneration.py. This script never saves the delivered master.
The generated comparison is geometric, not byte-for-byte FCStd identity.
"""
import os,sys,json,time,shutil,tempfile,subprocess,hashlib,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for p in ('/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib'):
    if Path(p).exists():sys.path.insert(0,p)
import FreeCAD as App,Part

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bounds(s):
    b=s.optimalBoundingBox(False,False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def main():
    t=time.time();master=ROOT/'BR_Ferry_Van_R01.FCStd';before=sha(master)
    fresh=Path(tempfile.mkdtemp(prefix='BR_Ferry_Van_R01_clean_',dir=ROOT.parent))
    (fresh/'source').mkdir();copied=[]
    for name in ('build_ferry.py','native.py','geometry.py','export_ferry.py'):
        src=ROOT/'source'/name;dst=fresh/'source'/name;shutil.copy2(src,dst)
        copied.append({'path':'source/'+name,'sha256':sha(src),'copy_matches':sha(src)==sha(dst)})
    cmd=[sys.executable,str(fresh/'source/build_ferry.py'),'--native-only']
    env=dict(os.environ,QT_QPA_PLATFORM='offscreen')
    result=subprocess.run(cmd,cwd=fresh,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (ROOT/'records/regeneration_build.log').write_text(result.stdout)
    report={'status':'RUNNING','runtime':App.Version(),'occ':Part.OCC_VERSION,
            'fresh_directory':str(fresh),'executed_command':cmd,'environment':{'QT_QPA_PLATFORM':'offscreen'},
            'build_returncode':result.returncode,'copied_source_files':copied,'master_sha256':before,
            'scope':'Clean copied-source native regeneration; geometric comparison of all printable/coupon/reference definitions. Separate delivered export readback does not imply clean regeneration of every preview or report.','definitions':[],'checks':[]}
    if result.returncode:
        report['status']='FAIL';report['reason']='Fresh source build failed.'
    else:
        man=json.loads((ROOT/'records/build_manifest.json').read_text());fm=json.loads((fresh/'records/build_manifest.json').read_text())
        new={p['id']:p for p in fm['parts']+fm['references']};old=man['parts']+man['references']
        a=App.openDocument(str(master));b=App.openDocument(str(fresh/'BR_Ferry_Van_R01.FCStd'))
        a.recompute();b.recompute()
        if a is b:raise RuntimeError('Fresh and delivered documents must be distinct.')
        report['checks'].append({'name':'Definition identity sets','status':'PASS' if set(new)=={r['id'] for r in old} else 'FAIL'})
        for p in old:
            s=a.getObject(p['object_name']).Shape;tshape=b.getObject(new[p['id']]['object_name']).Shape
            bb=bounds(s);fb=bounds(tshape);vd=abs(s.Volume-tshape.Volume);bd=max(abs(x-y) for x,y in zip(bb,fb))
            delta=abs(s.cut(tshape).Volume)+abs(tshape.cut(s).Volume)
            tol=max(1e-5,abs(s.Volume)*1e-8)
            ok=s.isValid() and tshape.isValid() and len(s.Solids)==len(tshape.Solids) and vd<=tol and bd<=1e-7 and delta<=tol
            report['definitions'].append({'id':p['id'],'status':'PASS' if ok else 'FAIL','master_solids':len(s.Solids),'fresh_solids':len(tshape.Solids),'master_volume_mm3':s.Volume,'fresh_volume_mm3':tshape.Volume,'absolute_volume_difference_mm3':vd,'maximum_bbox_difference_mm':bd,'symmetric_difference_mm3':delta,'volume_tolerance_mm3':tol})
            print('CLEAN_COMPARE',p['id'],'PASS' if ok else 'FAIL',flush=True)
        def structure(d):
            return {'types':dict(collections.Counter(o.TypeId for o in d.Objects)),
                    'expressions':sum(len(o.ExpressionEngine) for o in d.Objects if hasattr(o,'ExpressionEngine')),
                    'links':{o.Name:o.LinkedObject.Name for o in d.Objects if o.TypeId=='App::Link'},
                    'invalid':[o.Name for o in d.Objects if 'Invalid' in o.State or 'Error' in o.State]}
        sa,sb=structure(a),structure(b)
        report['structure']={'master':sa,'fresh':sb}
        report['checks'].append({'name':'Native object types, expressions and link sources reproduce','status':'PASS' if sa==sb and not sa['invalid'] else 'FAIL'})
        App.closeDocument(b.Name);App.closeDocument(a.Name)
        report['fresh_native_sha256']=sha(fresh/'BR_Ferry_Van_R01.FCStd')
        report['status']='PASS' if all(r['status']=='PASS' for r in report['definitions']+report['checks']) else 'FAIL'
    report['master_unchanged']=sha(master)==before
    if not report['master_unchanged']:report['status']='FAIL'
    report['elapsed_seconds']=time.time()-t
    report['summary']={'definitions':len(report['definitions']),'passed':sum(r['status']=='PASS' for r in report['definitions']),
        'maximum_bbox_difference_mm':max((r['maximum_bbox_difference_mm'] for r in report['definitions']),default=None),
        'maximum_volume_difference_mm3':max((r['absolute_volume_difference_mm3'] for r in report['definitions']),default=None),
        'maximum_symmetric_difference_mm3':max((r['symmetric_difference_mm3'] for r in report['definitions']),default=None)}
    (ROOT/'records/regeneration_validation.json').write_text(json.dumps(report,indent=2))
    print('REGENERATION',report['status'],report['summary'],flush=True)
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':
    rc=main();sys.stdout.flush();sys.stderr.flush();os._exit(rc)
