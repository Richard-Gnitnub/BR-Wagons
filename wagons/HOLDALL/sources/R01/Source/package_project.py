"""Create a complete delivery ZIP and SHA-256 manifests after verification.

Only this project directory is read. Accepted donor projects are not included
or modified. Temporary report-review pages and FreeCAD backup copies are not
delivery artifacts. Run only after all reports and export checks are final.
"""
from pathlib import Path
import hashlib,json,zipfile,argparse
ROOT=Path(__file__).resolve().parents[1]

def include(path):
    rel=path.relative_to(ROOT)
    if not path.is_file() or any(x.startswith('.') for x in rel.parts):return False
    if '__pycache__' in rel.parts or path.suffix=='.pyc':return False
    if path.suffix.lower() in ('.fcbak','.fcstd1'):return False
    if rel.parts[:2]==('reports','review'):return False
    if path.name.startswith('Norsk_Hydro_Holdall_R01.FCStd') and path.suffix!='.FCStd':return False
    if path.name=='SHA256SUMS.txt':return False
    return True

def main(output_dir=None):
    output=Path(output_dir).resolve() if output_dir else ROOT.parent
    output.mkdir(parents=True,exist_ok=True)
    files=sorted(p for p in ROOT.rglob('*') if include(p))
    lines=[hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(ROOT)) for p in files]
    manifest=ROOT/'SHA256SUMS.txt';manifest.write_text('\n'.join(lines)+'\n')
    archive=output/'Norsk_Hydro_Holdall_R01_Complete_Project.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files+[manifest]:z.write(p,str(Path(ROOT.name)/p.relative_to(ROOT)))
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    external=output/'Norsk_Hydro_Holdall_R01_Complete_Project.zip.sha256'
    external.write_text(digest+'  '+archive.name+'\n')
    # Read the actual archive and validate every stored checksum, including
    # byte-for-byte equality with the intended local final artifacts.
    with zipfile.ZipFile(archive) as z:
        bad=z.testzip()
        if bad:raise ValueError('ZIP CRC failure: '+bad)
        for row in lines:
            expected,name=row.split('  ',1)
            actual=hashlib.sha256(z.read(ROOT.name+'/'+name)).hexdigest()
            if actual!=expected:raise ValueError('Archive SHA-256 mismatch: '+name)
        members=len(z.infolist())
    result={'archive':str(archive),'sha256':digest,'checksum_file':str(external),'verified_members':members,'status':'PASS','uncompressed_bytes':sum(p.stat().st_size for p in files+[manifest]),'archive_bytes':archive.stat().st_size}
    (output/'Norsk_Hydro_Holdall_R01_Package_Verification.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output-dir');a=p.parse_args();main(a.output_dir)
