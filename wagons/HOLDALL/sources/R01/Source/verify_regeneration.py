"""Build a fresh native model from a clean copy of delivered source.

The regeneration is kept in a temporary directory. The accepted master and
all donor files are read only. Whole-file byte identity is not expected for
FreeCAD ZIP documents; native component identity is compared geometrically.
"""
import os,sys,json,time,shutil,tempfile,subprocess,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App,Part
ROOT=Path(__file__).resolve().parents[1]

def bounds(s):
    b=s.optimalBoundingBox(False,False)
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def main():
    start=time.time();scratch=Path(tempfile.mkdtemp(prefix='holdall_regeneration_',dir='/tmp'))
    shutil.copytree(ROOT/'source',scratch/'source',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    env=os.environ.copy();env['QT_QPA_PLATFORM']='offscreen';env['UCX_VFS_ENABLE']='n'
    command=[sys.executable,str(scratch/'source/build_holdall.py'),'--output-dir',str(scratch)]
    completed=subprocess.run(command,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (ROOT/'records/regeneration_console.txt').write_text(completed.stdout)
    if completed.returncode:
        raise RuntimeError('Clean source build failed; see records/regeneration_console.txt')
    accepted=json.loads((ROOT/'records/build_manifest.json').read_text());fresh=json.loads((scratch/'records/build_manifest.json').read_text())
    master_path=ROOT/accepted['native_file'];before=hashlib.sha256(master_path.read_bytes()).hexdigest()
    a=App.openDocument(str(master_path));b=App.openDocument(str(scratch/fresh['native_file']));a.recompute();b.recompute()
    if a.Name==b.Name or Path(a.FileName).resolve()==Path(b.FileName).resolve():
        raise RuntimeError('Regeneration comparison did not open two independent native files')
    compared_documents={'accepted_name':a.Name,'regenerated_name':b.Name,'accepted_file':a.FileName,'regenerated_file':b.FileName}
    freshrows={r['id']:r for r in fresh['parts']};parts=[];failures=[]
    for row in accepted['parts']:
        r=freshrows.get(row['id'])
        if not r:failures.append(row['id']+': missing');continue
        aa=Part.getShape(a.getObject(row['object_name']));bb=Part.getShape(b.getObject(r['object_name']))
        db=max(abs(x-y) for x,y in zip(bounds(aa),bounds(bb)));dv=abs(aa.Volume-bb.Volume)
        item={'id':row['id'],'valid':aa.isValid() and bb.isValid(),'same_solid_count':len(aa.Solids)==len(bb.Solids),'max_analytic_bound_difference_mm':db,'volume_difference_mm3':dv}
        good=item['valid'] and item['same_solid_count'] and db<2e-6
        if dv>1e-6:
            actual=max(aa.cut(bb).Volume,bb.cut(aa).Volume);item['two_way_native_difference_mm3']=actual;good=good and actual<1e-6
        item['status']='PASS' if good else 'FAIL';parts.append(item)
        if not good:failures.append(row['id'])
    App.closeDocument(a.Name);App.closeDocument(b.Name)
    after=hashlib.sha256(master_path.read_bytes()).hexdigest()
    checks=[{'id':'R01_clean_native_build','status':'PASS' if not fresh['build_errors'] else 'FAIL','method':'Copy delivered source into an empty temporary directory and run build_holdall.py in a fresh FreeCAD Python process','measured':{'returncode':completed.returncode,'objects':fresh['objects'],'returned_parts':len(fresh['parts']),'build_errors':fresh['build_errors']},'expected':'No source from donor folders, no cached native file, no custom proxy; complete valid build','notes':'No original source path is imported.'},
      {'id':'R02_component_agreement','status':'PASS' if not failures and len(parts)==len(accepted['parts']) else 'FAIL','method':'Analytic component bounds, solid counts, volumes and two-way BRep difference where needed','measured':{'parts':len(parts),'max_analytic_bound_difference_mm':max(x['max_analytic_bound_difference_mm'] for x in parts),'max_volume_difference_mm3':max(x['volume_difference_mm3'] for x in parts),'failures':failures},'expected':'Same accepted native geometry','notes':'FreeCAD file timestamps and GUI metadata need not be byte-identical.'},
      {'id':'R03_master_preserved','status':'PASS' if before==after else 'FAIL','method':'SHA-256 before and after read-only regeneration comparison','measured':{'before':before,'after':after},'expected':'Master unchanged','notes':''}]
    result={'project':accepted['project'],'status':'FAIL' if any(x['status']=='FAIL' for x in checks) else 'PASS','checks':checks,'parts':parts,'seconds':time.time()-start,'command':'QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_holdall.py --output-dir <empty-directory>','runtime':App.Version(),'occ':Part.OCC_VERSION,'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'source').glob('*.py'))},'temporary_build_path':str(scratch),'compared_documents':compared_documents}
    (ROOT/'records/regeneration_verification.json').write_text(json.dumps(result,indent=2))
    print('REGENERATION_DONE',result['status'],'PARTS',len(parts),'SECONDS',round(time.time()-start,2),flush=True)
    return result

if __name__=='__main__':
    main();sys.stdout.flush();sys.stderr.flush();os._exit(0)
