#!/usr/bin/env python3
"""Create and read back a complete OBA release archive with SHA-256 checksums."""
from pathlib import Path
import argparse,hashlib,json,os,zipfile
ROOT=Path(__file__).resolve().parents[1]

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def included(path,root):
    rel=path.relative_to(root)
    return path.is_file() and '__pycache__' not in rel.parts and path.suffix not in ('.pyc','.FCBak') and not path.name.endswith(('.writing','.FCStd1')) and path.name not in ('SHA256SUMS.txt','package_inventory.json')

def main(root,output):
    root=root.resolve();output=output.resolve()
    files=sorted((p for p in root.rglob('*') if included(p,root)),key=lambda p:p.relative_to(root).as_posix())
    entries=[{'path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in files]
    inventory={'project':'BR OBA R01','release_date':'2026-11-27','scope':'All files except this inventory and the checksum file. The SHA256SUMS file also covers this inventory.',
        'excluded':'Python caches, FreeCAD backup files and incomplete temporary writes. Accepted donor originals are outside this new project.',
        'native_sha256':sha(root/'BR_OBA_R01.FCStd'),'files':entries}
    inv=root/'records/package_inventory.json';inv.write_text(json.dumps(inventory,indent=2)+'\n');files.append(inv);files.sort(key=lambda p:p.relative_to(root).as_posix())
    checks=root/'SHA256SUMS.txt';checks.write_text(''.join(sha(p)+'  '+p.relative_to(root).as_posix()+'\n' for p in files));files.append(checks)
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for p in sorted(files,key=lambda p:p.relative_to(root).as_posix()):
            info=zipfile.ZipInfo(root.name+'/'+p.relative_to(root).as_posix(),(2026,11,27,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    problems=[]
    with zipfile.ZipFile(output) as z:
        bad=z.testzip()
        if bad:problems.append('CRC failure: '+bad)
        for p in files:
            member=root.name+'/'+p.relative_to(root).as_posix()
            if hashlib.sha256(z.read(member)).hexdigest()!=sha(p):problems.append('Hash mismatch: '+member)
        if len(z.namelist())!=len(files):problems.append('Member count mismatch')
    digest=sha(output);output.with_name(output.name+'.sha256').write_text(digest+'  '+output.name+'\n')
    result={'status':'FAIL' if problems else 'PASS','archive':str(output),'sha256':digest,'bytes':output.stat().st_size,'members':len(files),
        'native_sha256':inventory['native_sha256'],'readback':'Actual ZIP CRC and every archive member SHA-256 compared to the final local source bytes.','errors':problems}
    output.with_name(output.stem+'_Verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    if problems:raise SystemExit(2)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT);ap.add_argument('--output',type=Path,default=ROOT.parent/'BR_OBA_R01_Complete_Pack.zip');a=ap.parse_args();main(a.root,a.output)
