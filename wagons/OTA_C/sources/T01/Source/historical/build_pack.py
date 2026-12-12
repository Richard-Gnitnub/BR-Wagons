"""Create the complete OTA T01 release, excluding debug files and full photos."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parent
DEST=ROOT.parent/'OTA_112380_T01_Pack.zip'
native=json.loads((ROOT/'verification_ota_t01.json').read_text())
mesh=json.loads((ROOT/'mesh_checks_ota_t01.json').read_text())
if not native['PASS'] or not mesh['summary']['all_meshes_pass']:
    raise RuntimeError('Release requires passing native and actual-STL checks.')

names=[
    'OTA_112380_T01.FCStd','OTA_112380_T01_Exploded.FCStd',
    'OTA_112380_T01.step','OTA_112380_T01_Parts.3mf',
    'README.txt','OTA_112380_T01_Readme.txt',
    'OTA_112380_T01_Preview.png','OTA_112380_T01_Detail.png',
    'OTA_112380_T01_Exploded_Preview.png',
    'build_manifest.json','verification_ota_t01.json',
    'mesh_checks_ota_t01.json','3mf_checks_ota_t01.json','render_scene.json',
]
files=[ROOT/n for n in names]
files+=list(ROOT.glob('*.py'))
files+=list(ROOT.glob('render_*.png'))
files+=list((ROOT/'STL').glob('*.stl'))
files+=list((ROOT/'render_meshes').glob('*.stl'))
reference_names=[
    'BR_3D_Modelling_Standard_R01.txt','OTA_Prototype_Selection.txt',
    'OTA_Prototype_Selection.json','OTA_Conversion_Plan.txt',
    'oca_reuse_audit.json','OCA_Baseline_Preservation.json',
    'OTA_T01_Photo_Notes.txt','OTA_Selected_Photo_Manifest.json',
    'OTA_Handbrake_Photo_Registration.json','OTA_Handbrake_Detail_Check.json',
    'OTA_Handbrake_Silhouette_Check.png',
    'OT001A_Dimension_Excerpt.png','OT001B_Dimension_Excerpt.png',
    'OT001C_Dimension_Excerpt.png',
]
files += [ROOT/'reference_audit'/n for n in reference_names]
files=sorted(set(files),key=lambda p:p.relative_to(ROOT).as_posix())
missing=[str(p) for p in files if not p.is_file()]
if missing:raise FileNotFoundError(missing)
records=[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,
          'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
release={'release':'OTA112380 T01','scale':'1:76.2','units':'millimetres',
         'printed_components':39,'native_validation_pass':True,
         'stl_validation_pass':True,'physical_print_tested':False,
         'files':records,'manifest_excludes_its_own_hash':True,
         'reference_images':'Only original-diagram excerpts and the native silhouette check are bundled. Full third-party photographs are referenced by URL.'}
(ROOT/'release_manifest.json').write_text(json.dumps(release,indent=2))
contents=['OTA112380 T01 — COMPLETE MODEL PACK','',
          'Start with OTA_112380_T01.FCStd and OTA_112380_T01_Readme.txt.',
          'Exploded views use the same definitions inside each self-contained document.',
          'STL and geometry-only3MF exclude bought reference hardware.',
          'Source code, evidence notes and validation records are included.','',
          'CONTENTS']+[r['path'] for r in records]+['release_manifest.json','Pack_Contents.txt']
(ROOT/'Pack_Contents.txt').write_text('\n'.join(contents)+'\n')
files += [ROOT/'release_manifest.json',ROOT/'Pack_Contents.txt']
with zipfile.ZipFile(DEST,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in files:
        z.write(p,'OTA_112380_T01/'+p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(DEST) as z:
    bad=z.testzip()
    if bad:raise RuntimeError('ZIP integrity error: '+bad)
    if len(z.namelist())!=len(files):raise RuntimeError('ZIP member-count mismatch')
receipt={'file':str(DEST),'bytes':DEST.stat().st_size,'members':len(files),
         'sha256':hashlib.sha256(DEST.read_bytes()).hexdigest(),'integrity':'PASS'}
(ROOT/'pack_receipt.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))
