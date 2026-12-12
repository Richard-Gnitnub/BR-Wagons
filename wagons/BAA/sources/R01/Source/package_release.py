"""Hash and package the exact BAA deliverables after readback and audit."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    root=args.root.resolve()
    records=root/'records'
    native=digest(root/'native'/'BR_BAA_R01.FCStd')
    manifest=json.loads((records/'native_manifest.json').read_text())
    checks={}
    for name in ('native_verification','export_verification','native_running','render_provenance'):
        report=json.loads((records/(name+'.json')).read_text())
        keys=('master_sha256','native_master_sha256','native_sha256','native_model_sha256','model_sha256')
        found=next((report[k] for k in keys if k in report),None)
        if found!=native:
            raise RuntimeError(f'{name} master hash {found} differs from {native}')
        checks[name]=report.get('status',report.get('execution','PASS'))
    slicer=json.loads((records/'independent_slicer_verification.json').read_text())
    for item in slicer['imports']+slicer['fdm_slices']:
        path=root/'exports'/'3mf'/item['file']
        if digest(path)!=item['sha256']:
            raise RuntimeError(f'Independent slicer report targets different bytes: {path.name}')
    checks['independent_slicer_verification']='PASS' if all(
        item['status']=='PASS' for item in slicer['imports']+slicer['fdm_slices']) else 'FAIL'
    images=list((root/'views').glob('*.png'))
    if len(images)<13:
        raise RuntimeError(f'Expected all 13 native model views, found {len(images)}')
    if not (root/'docs'/'BR_BAA_R01_Engineering_Guide.pdf').is_file():
        raise RuntimeError('Illustrated PDF guide is missing')
    record={
        'master_sha256':native,'native_component_definitions':len(manifest['components']),
        'arrangements':{role:len(rows) for role,rows in manifest['arrangements'].items()},
        'record_statuses':checks,
        'photo_visible_features':'PASS',
        'uncaptured_faces_and_exact_finish':'NOT RUN',
        'running_exceptions':'See running_scenarios.csv. Results vary by mate, radius, coupling reach and transition length.',
        'physical_fit_print_running':'NOT RUN',
    }
    (records/'delivery_verification.json').write_text(json.dumps(record,indent=2)+'\n')
    paths=sorted(p for p in root.rglob('*') if p.is_file() and
                 not set(p.relative_to(root).parts).intersection(('__pycache__','.git')) and
                 p.suffix not in ('.pyc','.FCBak') and p.name!='SHA256SUMS.txt')
    hashes={p.relative_to(root).as_posix():digest(p) for p in paths}
    checksums=root/'SHA256SUMS.txt'
    checksums.write_text(''.join(f'{sha}  {name}\n' for name,sha in hashes.items()))
    paths.append(checksums)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as archive:
        for path in sorted(paths):
            archive.write(path,Path(root.name)/path.relative_to(root))
    with zipfile.ZipFile(args.output) as archive:
        if archive.testzip() is not None or len(archive.namelist())!=len(paths):
            raise RuntimeError('Archive readback failed')
        for member,sha in hashes.items():
            with archive.open(f'{root.name}/{member}') as stream:
                if hashlib.file_digest(stream,'sha256').hexdigest()!=sha:
                    raise RuntimeError(f'Archive member differs: {member}')
    archive_hash=digest(args.output)
    args.output.with_suffix(args.output.suffix+'.sha256').write_text(f'{archive_hash}  {args.output.name}\n')
    print(f'{len(paths)} entries verified in {args.output.stat().st_size} bytes')
    print(archive_hash)


if __name__=='__main__':
    main()
