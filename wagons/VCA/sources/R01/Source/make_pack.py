"""Create and verify the complete VCA ZIP and SHA-256 lists after final checks."""
from pathlib import Path
import hashlib,json,zipfile
import fitz

ROOT=Path(__file__).resolve().parents[1]
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def main():
    release=json.loads((ROOT/'records/release_verification.json').read_text())
    assert release['status'].startswith('DIGITAL CHECKS PASS')
    assert release['master_sha256']==sha(ROOT/'VCA_R01.FCStd')
    for row in release['evidence']:assert sha(ROOT/row['path'])==row['sha256'],row['path']
    with fitz.open(ROOT/'reports/VCA_R01_Engineering_Guide.pdf') as doc:
        text='\n'.join(pg.get_text() for pg in doc)
        assert 'Draft guide awaiting' not in text and 'Independent report not yet final' not in text
        assert 'PENDING' not in text
    assert (ROOT/'records/pdf_visual_review.json').is_file(), 'Final PDF visual review required'
    review=json.loads((ROOT/'records/pdf_visual_review.json').read_text())
    assert review['status']=='PASS'
    assert review['guide_sha256']==sha(ROOT/'reports/VCA_R01_Engineering_Guide.pdf')
    assert review['livery_sha256']==sha(ROOT/'livery/VCA_R01_Livery_Placement.pdf')
    paths=sorted(p for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts
                 and p.name!='SHA256SUMS.txt' and p.suffix not in ('.FCBak','.pyc')
                 and not p.name.endswith('_body_test.FCStd'))
    sums={str(p.relative_to(ROOT)):sha(p) for p in paths}
    checksum=ROOT/'SHA256SUMS.txt'
    checksum.write_text(''.join(h+'  '+name+'\n' for name,h in sums.items()))
    paths.append(checksum)
    target=ROOT.parent/'BR_VCA_R01_Complete_Pack.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for p in paths:z.write(p,str(Path('VCA_R01')/p.relative_to(ROOT)))
    with zipfile.ZipFile(target) as z:
        for name,expected in sums.items():
            data=z.read('VCA_R01/'+name)
            assert hashlib.sha256(data).hexdigest()==expected,name
        assert len(z.namelist())==len(paths)
    h=sha(target);outer=target.with_suffix('.sha256')
    outer.write_text(h+'  '+target.name+'\n')
    result={'archive':str(target),'sha256':h,'archive_bytes':target.stat().st_size,
        'file_count':len(paths),'uncompressed_bytes':sum(p.stat().st_size for p in paths),
        'status':'PASS','scope':'Every archive member read back; CRC checked by ZIP reader and SHA-256 compared with the file manifest. SHA256SUMS.txt excludes itself.'}
    (ROOT.parent/'VCA_R01_Pack_Check.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
