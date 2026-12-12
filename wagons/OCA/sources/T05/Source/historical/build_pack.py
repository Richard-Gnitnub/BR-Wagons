"""Package the final OCA T05 model and reproducible evidence; no raw source photos."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
manifest=json.loads((ROOT/'build_manifest.json').read_text())
files=[
'OCA_Wagon_T05.FCStd','OCA_Wagon_T05_Exploded.FCStd','OCA_Wagon_T05.step',
'README.txt','build_manifest.json','build_oca_t05.py',
 't04_frame_module.py','t04_suspension_module.py','t04_spring_detail_module.py',
 't05_body_module.py','t05_floor_module.py', 'presentation_common.py',
 'finish_freecad_views.py','render_oca_t05.py','make_preview.py',
 'verify_t05.py','check_stl_t05.py','check_freecad_views_t05.py','reexport_stls_t05.py',
 'verification_t05.json','verification_t05.txt','mesh_checks_t05.json','view_checks_t05.json',
 'render_scene.json','render_scene_metadata.json',
 'OCA_Wagon_T05_Preview.png','OCA_Wagon_T05_Detail.png','OCA_Wagon_T05_Exploded_Preview.png',
 'render_assembled.png','render_side.png','render_end.png','render_door_detail.png',
 'render_catch_detail.png','render_interior.png','render_exploded.png',
 'reference_audit/OC001A_Dimension_Audit.json','reference_audit/OC001A_Dimension_Audit.txt',
 'reference_audit/OC001A_Floor_Height_1298.png','reference_audit/OC001A_Side_Dimensions.png',
 'reference_audit/OC001A_Width_Dimensions.png','reference_audit/Body_Audit_Notes.txt',
 'reference_audit/T05_Body_Design_Decisions.json','reference_audit/body_features.json',
 'reference_audit/body_sections.json','reference_audit/Original_Reference_Readme.txt',
 'build_pack.py'
]
files += ['STL/'+e['file'] for e in manifest['stl_exports']]
files += ['render_meshes/'+name+'.stl' for name in manifest['printed_parts']+manifest['reference_parts']]
assert len(files)==len(set(files))
for f in files:
    if not (ROOT/f).is_file(): raise FileNotFoundError(f)
notes='''OCA WAGON T05 - PACK CONTENTS
=============================

Open OCA_Wagon_T05.FCStd for the assembled editable model.
Open OCA_Wagon_T05_Exploded.FCStd for the separated body view.
Read README.txt for dimensions, source limits, editing and component scope.

The STEP file is the assembled manufactured geometry for interchange.
STL/ contains22 individual model components, one per file.
render_meshes/ contains43 exact assembly meshes, including bought references;
these meshes are for the renderer, not the component print layout.

The three labelled PNG previews show the assembled model, details and body
explosion. Seven raw renders are also included. Reference_Audit excerpts and
JSON/TXT notes record the drawing and source-model decisions. The audit folder
uses the lowercase name reference_audit. The source photographer images and
original PJD1974 mesh files are not repackaged. Original links and provenance
are in README.txt and the retained source readme.

The native CAD uses normal FreeCAD features and does not need the Python
builder to remain editable. The builder and modules are provided for a fresh
rebuild. Further scripts reproduce the checks and previews. Mesh exports use
0.012mm linear and0.20rad angular deflection; no mesh repair was required.

Digital checks passed. Printing, physical fit and running were not tested.

Included files
--------------
'''.replace('contains22','contains 22').replace('contains43','contains 43').replace('0.012mm','0.012 mm').replace('and0.20rad','and 0.20 rad')
(ROOT/'Pack_Contents.txt').write_text(notes+'\n'.join(sorted(files+['Pack_Contents.txt','release_manifest.json']))+'\n')
files.append('Pack_Contents.txt')
release={'revision':'T05','scale':'1:76.2','assembly_native':'OCA_Wagon_T05.FCStd','printed_components':22,'geometry_verified':True,'physical_tested':False,'files':[]}
for f in sorted(files):
    data=(ROOT/f).read_bytes()
    release['files'].append({'path':f,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
(ROOT/'release_manifest.json').write_text(json.dumps(release,indent=2))
files.append('release_manifest.json')
out=ROOT.parent/'OCA_Wagon_T05_Pack.zip'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in sorted(files):z.write(ROOT/f,'OCA_Wagon_T05/'+f)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    assert len(z.namelist())==len(files)
print(json.dumps({'pack':str(out),'files':len(files),'bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()},indent=2))
