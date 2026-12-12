"""Verify exact BDA release evidence, write checksums and test the complete archive."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read(root,path):
    return json.loads((root/path).read_text())


def verify(root):
    master=sha(root/'native/BR_BDA_R01.FCStd')
    records=root/'records'
    exports=read(records,'export-verification.json')
    checks={}
    for name in ('native-verification','verification_bogie','regeneration-verification',
                 'export-verification','native-swing','verification_winch','fixed-fit-verification'):
        report=read(records,name+'.json')
        require(report['status']=='PASS',name+' has not passed')
        require(report.get('native_sha256',report.get('native_master_sha256'))==master,name+' uses another master')
        checks[name]='PASS'
    require(exports['native_manifest_sha256']==sha(records/'native-manifest.json'),'Native manifest changed')
    require(exports['export_script_sha256']==sha(root/'source/export_bda.py'),'Export source changed')

    export_entries=[exports['assembled_STEP'],exports['loaded_STEP'],*exports['geometry_3MF_plates']]
    for row in exports['components']:
        export_entries.extend(row[k] for k in ('step','stl','geometry_3mf') if k in row)
    on_disk={f.name:sha(f) for f in (root/'exports').rglob('*') if f.is_file()}
    require(len(export_entries)==sum(exports['counts'].values())==len(on_disk),'Export inventory is inconsistent')
    for row in export_entries:
        require(row['status']=='PASS' and on_disk.get(row['file'])==row['sha256'],
                f'Export checksum or status failed: {row["file"]}')

    running=read(records,'running_geometry.json')
    require(running['execution']=='PASS' and running['physical_trials']=='NOT RUN','Running results unclear')
    require(running['native_master']['sha256']==master,'Planar analysis uses another master')
    require(running['saved_solid_sweep_sha256']==sha(records/'native-swing.json'),'Solid sweep changed')
    require(running['source_sha256']==sha(root/'source/running_geometry.py'),'Planar source changed')
    require(running['inputs_sha256']==sha(records/'running_inputs.json'),'Planar inputs changed')
    native_swing=read(records,'native-swing.json')
    require(native_swing['source_sha256']==sha(root/'source/verify_native_swing.py'),'Swing source changed')
    require(native_swing['configuration_sha256']==sha(records/'native-swing-config.json'),'Swing settings changed')
    checks['planar_running_assessment']='PASS'

    views=read(root/'views','render_manifest.json')
    require(views['native']['native_sha256']==master,'Renders use another master')
    require(len(views['views'])==6,'Expected six views')
    for row in views['views']:
        path=root/'views'/(row['view']+'.png')
        require(sha(path)==row['png_sha256'],f'Render changed: {path.name}')
    checks['renders']='PASS'
    guide=read(records,'engineering_guide_verification.json')
    require(guide['native_sha256']==master and guide['render_record_sha256']==sha(root/'views/render_manifest.json'),
            'Guide provenance changed')
    require(guide['sha256']==sha(root/'docs'/guide['source_pdf']),'Guide changed')
    require(all(guide[k]=='PASS' for k in ('searchable_text_check','page_render','visual_review')),'Guide review incomplete')
    checks['guide']='PASS'

    slicer=read(records,'independent_slicer_verification.json')
    require(slicer['status']=='PASS' and slicer['physical_print']=='NOT RUN','Slicer or physical status changed')
    for row in slicer['imports']+slicer['fdm_slices']:
        require(on_disk.get(row['file'])==row['sha256'],'Slicer verified a different plate')
    checks['installed_slicer_import_and_fdm_toolpath']='PASS'
    for name in ('prototype-evidence.md','Reproduce.md','Physical_Running_Trial.md','Manufacturing_Notes.md',
                 'Digital_Running_Assessment.md'):
        require((root/'docs'/name).stat().st_size>100,f'Missing documentation {name}')
    for name in ('BR_3D_Modelling_Standard_R01.txt','BR_3D_Modelling_Reference_Guide_R01.pdf'):
        require((root/'reference'/name).stat().st_size>100,f'Missing reference {name}')
    checks['evidence_and_physical_status']='PASS'
    return dict(passed=True,status='PASS',scope='Exact digital delivery gate. Prototype and physical limitations are recorded separately.',
                native_sha256=master,checks=checks,exports=exports['counts'],
                physical_trials='NOT RUN')


def package(root, output):
    gate=verify(root)
    gate_path=root/'records/release-gate.json'
    gate_path.write_text(json.dumps(gate,indent=2)+'\n')
    file_list=sorted(f for f in root.rglob('*') if f.is_file() and f.name!='SHA256SUMS.txt')
    entries={f.relative_to(root).as_posix():sha(f) for f in file_list}
    manifest=root/'SHA256SUMS.txt'
    manifest.write_text(''.join(f'{value}  {key}\n' for key,value in entries.items()))
    output.parent.mkdir(parents=True,exist_ok=True)
    prefix='BR_BDA_R01/'
    with ZipFile(output,'w',ZIP_DEFLATED,compresslevel=6) as archive:
        for file in file_list+[manifest]:
            archive.write(file,prefix+file.relative_to(root).as_posix())
    with ZipFile(output) as archive:
        require(archive.testzip() is None,'ZIP CRC verification failed')
        require(len(archive.namelist())==len(entries)+1,'Wrong archive size')
        require(archive.read(prefix+manifest.name)==manifest.read_bytes(),'Archived manifest differs')
        for path,digest in entries.items():
            with archive.open(prefix+path) as stream:
                require(hashlib.file_digest(stream,'sha256').hexdigest()==digest,f'Archive mismatch: {path}')
    archive_hash=sha(output)
    output.with_suffix('.zip.sha256').write_text(f'{archive_hash}  {output.name}\n')
    return dict(passed=True,status='PASS',native_sha256=gate['native_sha256'],archive_sha256=archive_hash,
                verified_members=len(entries),archive_bytes=output.stat().st_size)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('archive',type=Path)
    args=parser.parse_args()
    result=package(args.root.resolve(),args.archive.resolve())
    print(json.dumps(result,indent=2))
