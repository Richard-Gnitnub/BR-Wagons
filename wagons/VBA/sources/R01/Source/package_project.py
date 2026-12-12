"""Package the current VBA R01 folder and verify archive bytes.

Does not run CAD, slicer or physical tests. Invoke only after the relevant
evidence and PDF/GUI reviews have been completed. Outputs go beside VBA_R01.
"""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    files = sorted(p for p in ROOT.rglob('*') if p.is_file()
                   and '__pycache__' not in p.parts
                   and p.name != 'SHA256SUMS.txt'
                   and p.suffix not in ('.pyc', '.FCBak', '.FCStd1'))
    if len(list(ROOT.glob('*.FCStd'))) != 1:
        raise RuntimeError('Keep only the delivery FCStd master in the project root.')
    hashes = {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files}
    sums = ROOT/'SHA256SUMS.txt'
    sums.write_text(''.join(f'{value}  {name}\n' for name,value in hashes.items()))
    files.append(sums)
    archive = ROOT.parent/'BR_VBA_200586_R01_Complete_Pack.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for path in files:
            z.write(path,ROOT.name+'/'+str(path.relative_to(ROOT)))
    with zipfile.ZipFile(archive) as z:
        bad=z.testzip()
        if bad is not None:
            raise RuntimeError('ZIP CRC error: '+bad)
        for name,expected in hashes.items():
            if digest(z.read(ROOT.name+'/'+name)) != expected:
                raise RuntimeError('Archive bytes changed: '+name)
    sha = digest(archive.read_bytes())
    archive.with_suffix('.zip.sha256').write_text(sha+'  '+archive.name+'\n')
    print(json.dumps({'archive':str(archive),'files':len(files),
                      'bytes':archive.stat().st_size,'sha256':sha,
                      'crc_and_each_file_hash':'PASS'},indent=2))


if __name__ == '__main__':
    main()
