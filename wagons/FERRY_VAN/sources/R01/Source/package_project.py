"""Create the complete project ZIP, checksum list and independent ZIP receipt."""
import json,hashlib,zipfile,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXCLUDED_NAMES={'__pycache__','.DS_Store'}
EXCLUDED_PREFIXES=('records/diagnostics/','records/native_baseline','records/render_preview')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def included(p):
    rel=p.relative_to(ROOT).as_posix()
    return p.is_file() and not any(x in EXCLUDED_NAMES for x in p.parts) and not rel.startswith(EXCLUDED_PREFIXES) and '.FCStd.' not in p.name and not p.name.endswith(('.FCStd1','.pyc','.tmp')) and p.name not in ('SHA256SUMS','package_inventory.json')
def main():
    required=['BR_Ferry_Van_R01.FCStd','README.txt','reports/BR_Ferry_Van_R01_Engineering_Guide.pdf','reports/BR_Ferry_Van_R01_Verification_Report.pdf','records/native_validation.json','records/export_validation.json','records/3mf_validation.json','records/regeneration_validation.json','records/visual_review.json']
    for name in required:
        if not (ROOT/name).is_file():raise RuntimeError('Required deliverable missing: '+name)
    for name in required[4:]:
        if json.loads((ROOT/name).read_text())['status']!='PASS':raise RuntimeError('Required digital check has not passed: '+name)
    master_sha=sha(ROOT/'BR_Ferry_Van_R01.FCStd')
    for name,key in [('native_validation.json','master_sha256'),('export_validation.json','native_master_sha256'),('regeneration_validation.json','master_sha256'),('view_configuration.json','master_sha256'),('detail_thickness_audit.json','master_sha256')]:
        if json.loads((ROOT/'records'/name).read_text())[key]!=master_sha:
            raise RuntimeError('Final model hash differs from verification evidence: '+name)
    ex=json.loads((ROOT/'records/export_validation.json').read_text())
    for part in ex['parts']:
        for name,expected in [(part['stl'],part['sha256']),(part['step']['path'],part['step']['sha256']),(part['assembly_stl_readback']['path'],part['assembly_stl_readback']['sha256'])]:
            if sha(ROOT/name)!=expected:raise RuntimeError('An export changed after readback: '+name)
    for row in ex['reference_meshes']+[ex['assembly_step']]:
        if sha(ROOT/row['path'])!=row['sha256']:raise RuntimeError('An assembly/reference export changed: '+row['path'])
    for row in json.loads((ROOT/'records/3mf_validation.json').read_text())['layouts']:
        if sha(ROOT/row['path'])!=row['sha256']:raise RuntimeError('A 3MF changed after readback: '+row['path'])
    sourcefiles=sorted((p for p in ROOT.rglob('*') if included(p)),key=lambda p:p.relative_to(ROOT).as_posix())
    inventory={'project':'BR Ferry Van R01','configuration':'B787148 VJX, Willesden,28June1986; documented appearance with recorded equipment/operational qualifications','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Complete delivered project; historical intermediate diagnostics and Python caches excluded. Native restored verification copies retained.','content_file_count_excluding_inventory_and_checksum':len(sourcefiles),'content_bytes_excluding_inventory_and_checksum':sum(p.stat().st_size for p in sourcefiles),'files':[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size} for p in sourcefiles]}
    inv=ROOT/'records/package_inventory.json';inv.write_text(json.dumps(inventory,indent=2))
    files=sorted(sourcefiles+[inv],key=lambda p:p.relative_to(ROOT).as_posix())
    sums=ROOT/'SHA256SUMS';sums.write_text(''.join(sha(p)+'  '+p.relative_to(ROOT).as_posix()+'\n' for p in files))
    archive=ROOT.parent/'BR_Ferry_Van_R01_Complete_Project.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files+[sums]:z.write(p,ROOT.name+'/'+p.relative_to(ROOT).as_posix())
    checks=[]
    with zipfile.ZipFile(archive) as z:
        crc=z.testzip()
        for p in files:
            member=ROOT.name+'/'+p.relative_to(ROOT).as_posix();actual=hashlib.sha256(z.read(member)).hexdigest()
            checks.append({'path':p.relative_to(ROOT).as_posix(),'match':actual==sha(p)})
        members=len(z.namelist())
    receipt={'status':'PASS' if crc is None and all(c['match'] for c in checks) else 'FAIL','archive':archive.name,'bytes':archive.stat().st_size,'sha256':sha(archive),'archive_crc_bad_member':crc,'archive_member_count':members,'sha256_entries_checked':len(checks),'mismatches':[c for c in checks if not c['match']],'master_sha256':sha(ROOT/'BR_Ferry_Van_R01.FCStd'),'physical_and_historical_scope':'Digital archive verification only; prototype and physical qualifications remain in the reports.'}
    (ROOT.parent/'BR_Ferry_Van_R01_Package_Verification.json').write_text(json.dumps(receipt,indent=2))
    (ROOT.parent/'BR_Ferry_Van_R01_Complete_Project.zip.sha256').write_text(receipt['sha256']+'  '+archive.name+'\n')
    print(json.dumps(receipt,indent=2))
    return 0 if receipt['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
