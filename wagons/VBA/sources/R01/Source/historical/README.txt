VBA R01 — BR 3D Models
OO, 1:76.2 — model units millimetres
Release: 25 November 2026

START HERE

Open VBA_R01.FCStd in FreeCAD. This is the editable master, built from
native Part features, constrained sketches and spreadsheet expressions.
Ordinary parameter edits need only FreeCAD and normal recompute; they do
not need the builder, an external donor model or a custom Python proxy.

Read reports/VBA_R01_Construction_Guide.pdf for the illustrated assembly,
materials, evidence and editing instructions. Read
reports/VBA_R01_Verification_Report.pdf for measured results and limits.

SUBJECT AND DATE

VBA 200586, BR Shildon Lot 3840, original diagram 1/286, BR design VB003F
issue 3. Railfreight red and grey at Stewarts Lane Depot, April 1988.
The newer LTSV photograph 24 record and labelled Thomas Young image give
10 April 1988. The original family article gives 12 April. The project
uses 10 April as the nominal date and retains the discrepancy.

The lot catalogue describes the batch as VAA; no primary record of
200586's original painted TOPS code or recoding date was found. Its
exact completion date is also unverified; published batch evidence spans
1974–75. The project does not assert a built-as-VBA or ex-VBB history.

The BR diagram specifies long-link suspension, air disc brakes and a hand
lever. VBB-to-VBA conversions elsewhere removed a through vacuum pipe from
already air-braked vans. The selected VBA has no modelled through vacuum
pipe. The photograph supports Railfreight branding, not literal Speedlink
lettering. Its revenue lettering is visible at an open day; a particular
loaded train working is not established by that photograph.

CONTENTS

VBA_R01.FCStd
  Editable native master. Parameters and ModelNotes explain the controls.

source/
  Complete builders, exporters, image/livery/report generators and
  independent validators. No donor model is needed to regenerate geometry.

exports/VBA_R01_Assembly.step
  25 separate vehicle solids in millimetres, at assembled rail datums.
  Bought wheels, metal fittings and coupons are excluded.

exports/resin/ and exports/fdm/
  30 individual STL files: 25 vehicle parts and 5 trial coupons.
  Each is one connected closed mesh, positioned at minimum Z = 0.

exports/3mf/
  VBA_R01_Resin_Shells.3mf — 2 objects.
  VBA_R01_Resin_Details.3mf — 21 objects including 3 resin coupons.
  VBA_R01_FDM_Trial_Layout.3mf — 7 objects including 2 FDM coupons.
  These are GEOMETRY-ONLY layouts, not prepared machine jobs. There are
  no support structures, exposure/material settings or toolpaths.

exports/*_assembly.stl and exports/bought_envelope_*.stl
  Assembly-coordinate review assets for reproducible illustrations.
  These are not extra manufacturing parts. Do not print the bought
  envelopes or reference couplings as working hardware.

views/
  Assembled, exploded, photo-comparison, both sides, both ends, roof,
  underside, detail, isolated-interface and coupon views. They are CPU
  renders of the actual exported geometry. Flat paint/lettering is a
  visualisation layer, not extra embossed geometry.

livery/
  Observed-side white outlined SVG, coloured placement proof and two-page
  PDF with a true-size proof and 50 mm ruler. Nimbus Sans is a disclosed
  lettering substitute. Tiny unreadable and opposite-side stencils are
  omitted. Exact paint shades and transfer printing remain unverified.

reports/
  Construction guide and verification report, in PDF and editable HTML.
  The HTML uses relative paths to the bundled views folder.

records/
  Completed brief, component and parameter inventories, source references,
  numeric photo/roof traces, preservation evidence and measured checks.
  JSON records carry scope, actual hashes and PASS / NOT RUN distinctions.

standard/
  BR 3D Modelling Reference Pack R01 core and Fine-Detail Railway Models
  profile text. Current resin/FDM instructions override the profile's
  older FDM-only starting process.

SHA256SUMS.txt
  Checksums of packaged project files, excluding this checksum file itself.

PARTS AND BOUGHT ITEMS

The vehicle uses 20 resin parts and 5 FDM parts. Five coupons are extra.
Eight vehicle solids are reused unchanged from VBB R02: four bearing
carriers and four hydraulic buffers. The bearing coupon also matches
exactly. The full classification and rationale are in Component_Record.csv.

Nominal bought items: two 12.5 mm wheelsets on 26 mm pinpoint axles, four
flanged bearings, eight M1.6 screws, four M1.6 nuts, two fine BR screw
couplings and formed wire/hose. All dimensions and fastener lengths need
actual measurement. M1.6 x 4 mm is a trial starting length, not certified
engagement. Screw couplings have only a 1.2 x 2.2 mm pilot opening; their
rear retention is not a proven product-specific interface.

Fine visible parts target Form Studio 1 resin printing. Alpha Model Resin
V1 at 50 micrometres is a proposed trial; installed resin is unconfirmed.
Hidden structural parts target X1C with unfilled PLA, a 0.4 mm nozzle and
0.12 mm layers as a provisional functional-part trial. No blanket shrink
scale is applied. JointClearance = 0.15 mm PER SIDE.

The doors do not slide and the cosmetic suspension is rigid. The resin
disc packs are stationary cosmetic representations of prototype rotating
wheel-mounted discs. Their removable attachment method must be qualified
before final assembly so the wheelsets remain serviceable.

NATIVE EDITING

Save a working copy. Change the yellow cells in Parameters, then use
FreeCAD's ordinary recompute command. Show only Assembled or Exploded.
Both arrangements are linked to ComponentDefinitions. Do not export
both linked groups as physical parts.

The Scale cell records 76.2; it is not a global scale-conversion control.
Converted dimensions are stored explicitly. The numbers of door wells
and ribs are fixed. Large edits and arbitrary combinations are not proved.

RoofRise, WallThickness, RecessWidth, JointClearance and Explode each
passed an actual change, measured response, restoration and saved reopen.
See the verification report for the exact tested values.

The native viewport has schematic per-face paint colours. Lettering and
the narrow red eaves-lip treatment are supplied separately in artwork and
rendered previews. A coplanar face boundary may appear in Flat Lines view;
it is not a raised panel line. Smooth roof/buffer geometry is native, not
recovered from a finely tessellated mesh.

COORDINATES AND MESH SETTINGS

X: longitudinal; zero at vehicle centre; End A negative, End B positive.
Y: transverse; Side L negative, Side R positive.
Z: height above rail. All values are millimetres.
The selected photograph shows Side L and part of End B.

FreeCAD display: View Deviation 0.01 PERCENT, Angular Deflection 5 degrees.
Standard mesh: 0.01 mm absolute deflection / 5 degrees, Relative=False.
Roof, roof coupon and buffers: 0.005 mm / 2 degrees, Relative=False.
Exporter angles are converted to radians explicitly. These are meshing
targets, not certified surface-error bounds or printer accuracy claims.

TESTED REGENERATION ENVIRONMENT

FreeCAD 1.0.0, OpenCASCADE 7.8.1, Linux.
FreeCAD Python: /usr/bin/python3 with /usr/lib/freecad-python3/lib.
Visuals: Python 3, NumPy, Pillow and a C++17 compiler (g++).
Artwork/reports: Python 3, fontTools, WeasyPrint, fontconfig and Nimbus Sans.
Python package versions are recorded in records/dependency_versions.json.
Fonts are not bundled. The SVG uses outlines and needs no font to display.

Use a NEW COPY of the complete folder. The commands below intentionally
write into that working copy; they must not replace accepted donor files.

cd /path/to/working-copy/VBA_R01
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vba.py --native-only
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py VBA_R01.FCStd --evidence records/view_configuration.json
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_vba.py
python3 source/make_layouts.py
python3 source/make_livery.py
python3 source/render_vba.py

On another FreeCAD installation, use its matching Python interpreter and
module location. GUI metadata configuration requires FreeCADGui and Qt.
Source reconstruction does not require any donor ZIP or network access.

RUN THE INDEPENDENT CHECKS AFTER REGENERATION

QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vba.py --phase baseline --report records/native_phases/baseline.json --work ../verification_work
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vba.py --phase edits --report records/native_phases/edits.json --work ../verification_work
python3 source/consolidate_native_reports.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vba_exports.py
python3 source/make_reports.py

Regenerating a document changes file hashes. Repeat actual GUI inspection,
PDF rendering and visual review; do not relabel the old review records as
results for new files. Donor-comparison checks need the preserved donor
pack paths referenced in source/verify_reuse.py. They are separate from
self-contained VBA construction.

Before make_reports.py, refresh the GUI review, clean-regeneration and any
affected reuse evidence as well as the native/export results. The report
generator rejects stale master or exchange-file hashes. Do not change an
old record's hash to bypass that check; rerun/review the relevant evidence.

The delivered clean source regeneration was independently checked:

QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vba.py --native-only --output-dir ../audit/regeneration
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_regeneration.py --fresh ../audit/regeneration/VBA_R01.FCStd

Read source/verify_regeneration.py --help for manifest/log options. Its
report establishes geometric regeneration, not binary-identical FCStd ZIPs.

VERIFICATION SUMMARY AND LIMITS

97 / 97 native checks passed. All 300 physical component pairs cleared
the defined overlap tests. STEP, all 30 individual print STLs and all
three 3MF layouts passed actual readback. All 33 definitions regenerated
with zero volume, placed-bound and Boolean difference.

Wall/interface checks sample 15 specified features; they do not certify a
global minimum wall thickness. Mesh closure, connectivity, manifoldness,
winding, facets, units, orientation and native agreement were checked.
A separate global mesh self-intersection certification was NOT RUN.

SLICER SUPPORT/LAYER REVIEW: NOT RUN.
PRINTING, WASHING/CURING, CURED FIT AND PHYSICAL ASSEMBLY: NOT RUN.
TRANSFER PRINTING/APPLICATION AND TRACK-RUNNING TRIALS: NOT RUN.

The reverse side, complete ends and hidden underframe details are only
partly corroborated. Spring leaf count, tiny fittings/fasteners, roof seams,
unreadable lettering and exact colours remain open. Nominal wheel/axle
clearance envelopes do not certify an actual wheelset standard or physical
running. See the prototype and fidelity records for each distinction.

SOURCE RIGHTS AND RETENTION

The package contains original CAD, code, numeric traces, records and CAD
renders. Source photos, scanned BR diagrams and font files are not
redistributed. Their URLs are retained in the guide and research record.
The accepted VBB R02, VAA R01, VDA R01, VCA R01 and Reference Pack R01
files remain unchanged. This is a separate VBA R01 project.
