#!/usr/bin/env python3
"""Package the complete current project and verify actual ZIP-member bytes.

The package contains SHA256SUMS.txt and FILE_MANIFEST.json. The archive receipt
sits beside the ZIP because a file cannot contain its own final byte checksum.
"""
from pathlib import Path
import argparse,datetime,hashlib,json,zipfile
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT.parent/'OTA_ExVDA_R01_Complete_Pack.zip');a=p.parse_args()
output=a.output.resolve()
if output.is_relative_to(ROOT):raise SystemExit('Place the archive outside the project directory.')
sha=lambda data:hashlib.sha256(data).hexdigest()
excluded={'FILE_MANIFEST.json','SHA256SUMS.txt'}
files=sorted(x for x in ROOT.rglob('*') if x.is_file() and x.name not in excluded and '__pycache__' not in x.parts and x.suffix.lower() not in {'.pyc','.fcbak'} and not x.name.startswith('.'))
manifest={'project':'OTA Ex-VDA R01','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'units':'mm','scale':'OO 1:76.2','historical_scope':'T200945, undated loaded Mossend photograph; not a verified 1988–89 condition','files':[{'path':x.relative_to(ROOT).as_posix(),'size_bytes':x.stat().st_size,'sha256':sha(x.read_bytes())}for x in files]}
(ROOT/'FILE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
files.append(ROOT/'FILE_MANIFEST.json');files.sort()
(ROOT/'SHA256SUMS.txt').write_text(''.join(sha(x.read_bytes())+'  '+x.relative_to(ROOT).as_posix()+'\n'for x in files))
files.append(ROOT/'SHA256SUMS.txt');files.sort()
expected={f'OTA_ExVDA_R01/{x.relative_to(ROOT).as_posix()}':sha(x.read_bytes())for x in files}
output.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=True)as z:
    for x in files:z.write(x,f'OTA_ExVDA_R01/{x.relative_to(ROOT).as_posix()}')
errors=[]
with zipfile.ZipFile(output)as z:
    bad=z.testzip()
    if bad:errors.append('CRC error '+bad)
    if set(z.namelist())!=set(expected):errors.append('ZIP membership differs')
    for n,h in expected.items():
        if sha(z.read(n))!=h:errors.append('ZIP hash mismatch '+n)
receipt={'archive':output.name,'archive_sha256':sha(output.read_bytes()),'size_bytes':output.stat().st_size,'file_count':len(files),'zip_crc_and_member_sha256_status':'PASS'if not errors else'FAIL','errors':errors,'native_sha256':sha((ROOT/'OTA_ExVDA_R01.FCStd').read_bytes()),'pdf_sha256':sha((ROOT/'OTA_ExVDA_R01_Construction_and_Verification.pdf').read_bytes())}
output.with_suffix('.verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
if errors:raise SystemExit(1)
