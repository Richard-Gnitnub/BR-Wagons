#!/usr/bin/env python3
"""Package R02 after native, side, mesh, presentation and visual checks.

Writes summary/index/archive files only. It never changes any CAD geometry.
"""
from pathlib import Path
import hashlib,json,struct,zipfile
ROOT=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda n:json.loads((ROOT/n).read_text())
m=read('build_manifest.json');native=read('verification_native_independent.json')
final_native=read('verification_native_correction_continuity.json')
hinge_edit=read('evidence/Hinge_Parameter_Check_R02.json')
floor_access=read('evidence/Floor_Access_Check_R02.json')
meshes=read('mesh_and_3mf_verification.json');views=read('export_view_verification.json')
continuity=read('verification_native_appearance_continuity.json')
side=read('evidence/Side_Geometry_Check_R02.json')
render=read('renders/render_metadata.json');visual=read('visual_release_review.json')
render_integrity=read('render_mesh_integrity.json');pdf_review=read('pdf_visual_review.json')
assert native['checks'] and all(c['status']=='PASS' for c in native['checks'])
assert final_native.get('status',final_native.get('overall_status'))=='PASS'
assert not final_native.get('checks') or all(c['status']=='PASS' for c in final_native['checks'])
assert hinge_edit.get('status',hinge_edit.get('overall_status'))=='PASS'
assert floor_access.get('status',floor_access.get('overall_status'))=='PASS'
assert meshes['status']=='PASS' and views['overall_status']=='PASS'
assert meshes['manifest_sha256']==sha(ROOT/'build_manifest.json')
assert continuity.get('overall_status',continuity.get('status'))=='PASS'
assert side.get('status',side.get('overall_status'))=='PASS'
assert visual['status']=='PASS'
assert render_integrity.get('status',render_integrity.get('overall_status'))=='PASS'
assert pdf_review['status']=='PASS'
assert sha(ROOT/pdf_review['guide']['file'])==pdf_review['guide']['sha256']
assert sha(ROOT/pdf_review['comparison']['file'])==pdf_review['comparison']['sha256']
assert sha(ROOT/pdf_review['comparison']['png_file'])==pdf_review['comparison']['png_sha256']
assert visual['render_metadata_sha256']==sha(ROOT/'renders/render_metadata.json')
assert visual['independent_prototype_review']['sha256']==sha(ROOT/visual['independent_prototype_review']['file'])
for part in render_integrity['parts']:
    assert part['status']=='PASS' and all(part['checks'].values()),part['name']
    assert part['stl_sha256']==sha(ROOT/'render_meshes'/(part['name']+'.stl')),part['name']
assert render['source_manifest_sha256']==sha(ROOT/'render_scene.json')
expected_views={'isometric','detail','side','side_other','end','end_other','interior','underside','exploded'}
assert set(render['views'])==expected_views
for x in render['objects']:
    path=ROOT/x['mesh_file'];assert sha(path)==x['sha256'],path
    assert struct.unpack_from('<I',path.read_bytes(),80)[0]==x['triangle_count'],path
for name in expected_views:
    record=render['views'][name];assert record['status']=='PASS'
    path=ROOT/'renders'/record['file'];assert sha(path)==visual['renders'][name]['sha256'],path
master=ROOT/'Bass_ZDA_R02.FCStd';native_hash=sha(master)
assert native_hash in json.dumps(continuity),'Final master hash missing from continuity record'
changed=[p for p in m['parts'] if (p['name'].startswith(('BodyDoor','BodyStanchion','HandbrakeAssembly')) or p['name']=='TimberFloorInsertBody')]
assert len(changed)==13 and len(m['parts'])==34
triangles=sum(x['triangles'] for x in m['parts'])
check_names='\n'.join('PASS  '+c['check'] for c in native['checks'])
summary=f'''BASS DC112006 R02 - SIDE CORRECTION AND VALIDATION
24 November 2026 | OO 1:76.2 | millimetres

R01 SIDE REVIEW SUPERSEDED
The R01 detailed-side judgement was inadequate. Native validity and exact
preservation did not establish prototype fidelity. R02 corrects six doors,
four post receivers, two handbrakes and the lift-out floor. It preserves the
21 unaffected R01 physical parts and keeps the original post cores inside
the new receivers.
R01 remains available as the earlier revision.

CORRECTED GEOMETRY
- Independent outer-sheet datum, 0.10 mm estimated allowance.
- 0.50 mm resin wall reinforced inward, with a local rebate at the seat.
- Floor narrowed 0.80 mm to 30.955381 mm, preserving a clear vertical removal path.
- 0.785827 mm open channel projection, shaped rib tips and folded top rail.
- Shaped non-working hinge links, rounded eyes/pins, lower post receivers.
- Oval supported U-chain relief and distinct anchors on the door faces.
- Short pivoted brake crank, two lower bars, separate upper grip/upturned tip.
The former approximately 40 mm free tail and extra white bars were erroneous.

NATIVE CHECKS
{len(m['parts'])} manufactured components. The representative native behaviour
checks below passed on the initial R02 snapshot. The native hinge correction,
final geometry/link/reopen continuity and the repaired pin control were then
checked separately; their hash chain connects those results to the delivered
master. The 20-check snapshot is not silently presented as a test of later bytes.
{check_names}

The focused side-section/contact record is evidence/Side_Geometry_Check_R02.json.
It records sampled sections and changed-part contacts. It does not establish
a global minimum-wall distribution or every possible parameter combination.
The native edit trials use a disposable copy and restore/reopen the baseline.
The final appearance-continuity check connects those tests to the delivered
master. Source geometry remains editable through standard native features.
The final floor access record separately verifies the full vertical extraction
envelope and the wall-thickness-to-floor-width dependency: seven checks passed.

EXPORT AND PRESENTATION
34 individual STLs; {triangles:,} triangles. Actual STL/3MF/STEP files were
read back; see mesh_and_3mf_verification.json and export_view_verification.json.
Exact-degenerate float32 facet cleanup is recorded in stl_rounding_cleanup.json.
The separate stl_boundary_seam_cleanup.json top-rail boundary correction records actual displacements
and topology/volume checks. Neither export cleanup changes the native model.
The unintended sealed dummy-hinge clearances were corrected in native CAD
before final export, keeping the visible eye/pin dimensions unchanged.
Revised doors, posts and floor plus Bass fittings use 0.005 mm / 2 degrees absolute meshing;
unchanged inherited parts use 0.01 mm / 5 degrees. Relative=False.
Nine actual exported-mesh views were inspected; render input hashes match.
Exact oriented triangle comparison confirms that the saved Blender model parts
use the exported coordinates, flat faces and no geometry-changing modifiers.
Native colours/visibility/camera data are separately checked. Native face
colours approximate a spanning paint boundary; the mesh renderer uses the
floor-height shader without changing mesh coordinates. No OpenGL session is
claimed. The painted model remains unlettered and uses illustrative shades.

PHOTOGRAPHIC AND MANUFACTURING LIMITS
The inspected evidence supports the revised visible topology and proportions.
Exact sheet gauge, hinge/receiver sizes and crank contour remain estimates.
The guide head retains a simplified straight/squared section. Chains remain
supported relief, not loose alternating-link chains or working hardware.
The 0.10 mm exterior sheet allowance is not a measured 7.62 mm steel gauge.
Upper printable interior width is31.155381 mm; nominal floor-seat datum is
31.955381 mm. The narrowed floor retains0.10 mm clearance through the upper wall opening
and existing post notches; its full vertical removal envelope is verified.
Seated clearance to the locally rebated wall is 0.50 mm. The 0.05 mm rebate
height remains a datum, not the limiting removal clearance. Retained underframe and ends are decoupled
from the revised door wall-thickness control.
The 0.12 mm supported chain borders and approximately0.18-0.21 mm lower reliefs
remain delicate trial features. Physical support/removal/paint performance
is unqualified. No new bearing-fit approval gate is imposed.

NOT RUN / UNRESOLVED
- PreForm supports, orientation, resin settings and layer inspection.
- Physical printing, wash/cure distortion, final fit, strength and running.
- Global minimum-wall and triangle self-intersection analysis.
- FreeCAD OpenGL visual inspection and FreeCAD1.1.4 compatibility testing.
- Inboard shaft/support behind the visible crank boss and operating linkage
  are omitted; the short crank does not represent a complete pivot mechanism.
- Full far-side arrangement, brake-disc layout,
  exact buffer type/stroke, some end fittings and turnover-bolster detail.
- Individual Paul Bartlett photographs; gallery text was available, images
  were inaccessible. Detailed correction used inspected Tom Smith/Martyn Read
  photographs and RAIB Bulletin05/2009 Figure4.

DELIVERY
Bass_ZDA_R02.FCStd is the native master. The exploded FCStd is a complete
opening-view copy, not an external live link. The STEP/STL/3MF exports do not
retain the native feature history. Geometry-only3MF layouts have no supports,
resin settings, raft allowances or shrinkage compensation.
Final native SHA256: {native_hash}
'''
for a,b in [('is31.','is 31.'),('retains0.','retains 0.'),('and0.','and 0.'),('approximately0.','approximately 0.'),('FreeCAD1.','FreeCAD 1.'),('Bulletin05/2009 Figure4','Bulletin 05/2009 Figure 4'),('Geometry-only3MF','Geometry-only 3MF')]:summary=summary.replace(a,b)
(ROOT/'Validation_Record.txt').write_text(summary)
rows=['BASS R02 - PHYSICAL PART INDEX','All STL coordinates are positive XYZ; all dimensions are millimetres.','']
for p in m['parts']:
    flag='REVISED' if p in changed else 'UNCHANGED FROM R01'
    rows.append(f"{p['stl']} | {flag} | {' x '.join(f'{v:.3f}' for v in p['size_mm'])} mm | {p['triangles']:,} triangles | {p['material_role']}")
(ROOT/'Parts_Index.txt').write_text('\n'.join(rows)+'\n')
contents='''BASS R02 - PACK CONTENTS

Bass_ZDA_R02.FCStd                  Editable master, linked assembled/exploded views
Bass_ZDA_R02_Exploded.FCStd         Companion opening-view copy
Bass_ZDA_R02_Guide.pdf              Illustrated correction, evidence, editing and assembly
Bass_ZDA_R02_Side_Comparison.*      Before/after PDF and PNG of the actual CAD detail
Bass_ZDA_R02.step                  34 physical solids in assembly coordinates
Bass_ZDA_R02_Parts.3mf              Geometry-only packing layout, no print supports
STL/                              34 individual physical components
render_meshes/                    Exact render geometry and reference envelopes
renders/                          Nine inspected views and their input metadata
README.txt                        Usage, correction summary and evidence limits
Completed_Brief.txt                R02 subject, retained datums and manufacturing choices
Hardware_and_Fit_Notes.txt          Unchanged bought parts and model interfaces
Parts_Index.txt                    All STL names with revised/unchanged status
Parameters_Bass.csv                Fitting controls and definitions
Parameters_OCA.csv                 Body/chassis controls, including revised side parameters
Validation_Record.txt              Current results and honest scope limits
verification_*.json                Native behaviour and appearance continuity
mesh_and_3mf_verification.*         Actual mesh topology and readback
export_view_verification.*         STEP and saved GUI data checks
stl_boundary_seam_cleanup.json     Bounded top-rail export correction
native_hinge_correction.json       Explicit native sealed-void correction
native_floor_correction.json       Narrower floor with retained inner notch coordinates
native_final_metadata_update.json  Metadata-only final changes, geometry payloads preserved
visual_release_review.json         Actual nine-view inspection and explicit limitations
pdf_visual_review.json             Proof of all guide and comparison pages
evidence/                         Current side audit, analytical trace and source links
source/                           Retained R01/OCA sources and native construction modules
Pipeline_R02.txt                   Tested reconstruction/export command order
*.py                              Builders, exporters, validators and guide source
release_manifest.json             SHA256 and byte size of packaged files

The earlier R01 review under source is history and explicitly superseded.
No photographer image is redistributed. The Blender working file and
validation work copies are intermediate files and are not in this archive.
'''
(ROOT/'Pack_Contents.txt').write_text(contents)
def included(p):
    return (p.is_file() and '__pycache__' not in p.parts and 'work' not in p.relative_to(ROOT).parts
            and p.suffix not in {'.FCBak','.pyc','.blend','.blend1'}
            and not p.name.endswith('.FCStd1') and not p.name.startswith('_validation')
            and p.name!='release_manifest.json')
files=sorted(p for p in ROOT.rglob('*') if included(p))
index={'model':m['model'],'date':'2026-11-24','status':'Digital checks passed within recorded scope; physical printing/fit/running NOT RUN','master_sha256':native_hash,'changed_parts':[p['name'] for p in changed],'files':[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in files]}
(ROOT/'release_manifest.json').write_text(json.dumps(index,indent=2));files.append(ROOT/'release_manifest.json')
archive=ROOT.parent/'Bass_ZDA_R02_Pack.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in files:z.write(p,str(Path(ROOT.name)/p.relative_to(ROOT)))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
changed_archive=ROOT.parent/'Bass_ZDA_R02_Changed_Parts.zip'
with zipfile.ZipFile(changed_archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in changed:z.write(ROOT/'STL'/p['stl'],'Bass_ZDA_R02_Changed_Parts/'+p['stl'])
    z.writestr('Bass_ZDA_R02_Changed_Parts/READ_ME.txt','Replace the six R01 doors, four posts, two handbrakes and the floor insert with these R02 parts. The other21 physical parts retain R01 geometry. The floor is 0.80 mm narrower to retain lift-out access through the reinforced walls. Model units millimetres. These files have no print supports or resin settings. Read the R02 guide and validation record before manufacture.\n'.replace('other21','other 21'))
with zipfile.ZipFile(changed_archive) as z:assert z.testzip() is None
receipt={'master_sha256':native_hash,'archives':[{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)} for p in [archive,changed_archive]],'packaged_files':len(files),'changed_stls':len(changed)}
(ROOT.parent/'Bass_ZDA_R02_Pack_Receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
