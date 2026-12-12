OTA EX-VDA R01
OO 1:76.2 | Model units: millimetres | Separate project

START HERE
Read OTA_ExVDA_R01_Construction_and_Verification.pdf for the illustrated
construction, evidence, assembly sequence and remaining acceptance checks.
Open OTA_ExVDA_R01.FCStd in FreeCAD. It is the editable native master. The
Parameters spreadsheet drives stock FreeCAD features through ordinary recompute;
the saved document needs no external builder, donor FCStd or custom Python proxy
for normal editing. Assembled and Exploded use links to the same definitions.
Explode changes presentation placements only. Read the parameter inventory and
reports/Manufacturing_and_Assembly_Brief.txt before changing interfaces.

SUBJECT AND HISTORICAL LIMIT
The model interprets T200945, photographed loaded with timber at Mossend by Tom
Smith and hosted by Martyn Read. The photograph has no capture date. A Transrail-
era or later condition is inferred from the T prefix. This is an undated fallback,
not a verified 1988–89 configuration or an identified dated traffic working.

Original 200945 was built at BR Ashford in 1976, lot 3855, in batch 200650–200979.
The inspected VD001A Issue 3 sheet links that lot to diagram 1/284 and long-link
suspension. Individual records establish OTA/OT002A by 1 August 1994 and later
OTA-D/OT002A listings. Exact conversion date and individual works attribution
remain unresolved; association with the 1988 Cardiff Cathays programme is an
inference. The selected finish is the photographed Kronospan blue/grey treatment
with yellow lower stanchions. No Thames Board treatment was inherited.

Eight load stanchions are interpreted on the photographed side. The hidden side's
eight positions remain an editable inference; the original OT002A diagram shows
ten on one side. Vacant pockets are unresolved. End A depicts one prominent
visible intermediate rib. Adjacent-wagon occlusion leaves the far cornerpost's
identity uncertain; the two observed logo-bearing members are provisionally
assigned to the working outer-post faces. End B uses two type-based intermediate
ribs as an inference. No historical alteration date is claimed.

Sources and qualifications: reports/OTA_ExVDA_R01_prototype_source_record.txt,
reports/photo_trace_T200945_notes.txt and the associated JSON records.
Photo: https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OTA-timber-carriers/i-dqgmPhW/A
Individual record: http://www.ltsv.com/rd/number_detail.php?id=WA-200945

CONTENTS AND PART COUNTS
The native component manifest contains 68 definitions: 56 printed vehicle parts,
seven trial coupons, two optional load trays and three bought/formed hardware
reference parts. Additional wheelset and timber envelopes are reference geometry.
There are 65 individual manufacturing STEP/STL files, counting coupons and trays.

exports/step/OTA_ExVDA_R01_Empty_Assembly.step contains the 56 printed vehicle
solids at assembled datums. Bought wheelsets and other hardware envelopes are
separate in exports/step/OTA_ExVDA_R01_Hardware_Reference_DO_NOT_PRINT.step.
Individual STEP files are in exports/step/parts/.
Print-oriented STLs are separated into exports/stl/resin/ and exports/stl/fdm/.
exports/assembled_mesh/ holds source-coordinate rendering meshes and its manifest;
reference hardware and representative timber meshes are explicitly DO NOT PRINT.
exports/3mf/ contains five resin and one FDM geometry-only layouts. These contain
no supports, exposure/material profile, layer settings or machine toolpaths.
views/ contains assembled, exploded, orthographic and detail studies, with the
representative load option labelled separately. Comparison angles are approximate.
artwork/ contains path-based SVGs, a preview, placement CSV and qualification guide.
Only supported near-side/end lettering is supplied; unreadable tare text is omitted.
reports/ and verification/ contain the provenance, component decisions, parameter
inventory, manufacturing brief, assembly guidance and measured verification.

MANUFACTURE AND ACCEPTANCE
Visible parts prioritise Form Studio 1 resin; hidden functional parts use X1C FDM.
Material, shrinkage, fit, reinforcement and support choices remain provisional
where actual stock or physical tests were unavailable. Bought metal wheelsets,
bearings, screws, brass stanchion cores and restraint materials require the checks
listed in the manufacturing guidance. The empty wagon supports its own ends and
posts; the optional load is not its structural brace.

The digital reports distinguish PASS, FAIL, NOT RUN and NOT APPLICABLE. Actual
STEP/STL/3MF files were reopened and checked; native editing, restoration,
reopening, interfaces and regeneration have separate records. Historical
uncertainty is not converted into a geometry PASS. Physical printing, washing,
curing, assembly fit, transfer application, stanchion durability, loaded stability
and track-running trials remain NOT RUN. Curve calculations are geometric
assessments, not physical running qualifications.

The applicable standard is the supplied BR 3D Modelling Reference Pack R01,
including its Fine-Detail Railway Models profile with the documented resin/FDM
adaptation. Display settings are 0.01% deviation and 5 degrees. Export mesh targets
are 0.005 mm / 2 degrees for resin and 0.01 mm / 5 degrees for FDM, Relative=False.

PRESERVATION AND REGENERATION
VDA R01 was the principal donor candidate. Its supplied helper files in
source/donor_vda/ remain exact copies; this project's builder makes its own
document and records changed components. Accepted VDA R01, OCA-derived OTA
112380 T01, OCA, VBB R02 and VBA R01 files were preserved. Their audit records are
in verification/. Historical iteration records are labelled superseded.

Use source/REGENERATION.txt for the tested build/view/export/render/artwork/audit
sequence. Use a separate working copy when regenerating. The tested native runtime
is FreeCAD 1.0.0 with OpenCascade 7.8.1. STEP is exchange geometry; the FCStd retains
the editable construction. Check the supplied checksum manifest when unpacking.

PACKAGE INTEGRITY
Run python3 source/verify_package.py from any directory, or run sha256sum --check
SHA256SUMS.txt inside the unpacked project. FILE_MANIFEST.json lists each deliverable.
The separate archive receipt checks the actual ZIP member bytes and whole ZIP hash.
source/package_release.py reproduces packaging; keep its output outside the project.
