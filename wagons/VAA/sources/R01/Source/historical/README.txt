BR 3D MODELS — VAA 200116 — R01
OO, 1:76.2. Tees Yard, 25 September 1988.
25 November 2026

START HERE

1. Read reports/VAA_R01_Engineering_Guide.pdf for the evidence, construction,
   manufacturing assumptions, assembly sequence and unresolved detail.
2. Read reports/VAA_R01_Verification_Report.pdf for the actual digital checks.
3. Open VAA_R01.FCStd in FreeCAD. The saved document edits and recomputes with
   stock FreeCAD features; it does not need the build source to open or edit.
4. Use the yellow Parameters cells. Read their evidence and limit columns.
   Nine aliases are record-only; parameter_behaviour_record.json identifies them.

RELEASE SCOPE

Digital construction and the recorded checks are complete. Physical production
is not qualified. The only accessible dated selected-wagon photograph is a
150 x 83 pixel thumbnail. Ventilator dimensions have broad uncertainty; fine
construction, reverse condition, brake routing and small markings remain open.
Original BR VA001D supplies the principal dimensions and equipment; it names
lot 3685 and original diagram 1/267. The original 1/267/F-S works detail was not
recovered. The report separates documented, estimated, inferred and manufacture
values. Later barrier/departmental/preserved alterations are excluded.

FILES

VAA_R01.FCStd
  Editable native master: 27 printed assembly parts, five coupons, three metal
  reference definitions, bought wheel/axle envelopes and 60 linked instances.
  50 fully constrained sketches; no custom Python proxy dependency.

exports/VAA_R01_Assembly.step
  Geometry-exchange assembly of the 27 printed physical components. It excludes
  coupons, duplicate linked arrangements and bought-component reference shapes.
  STEP does not carry the native construction history.

exports/resin/*.stl
exports/fdm/*.stl
  The 32 individual printable files (27 assembly components + five coupons).
  Model units are millimetres. Each has minimum Z=0. Floor/carrier rotations
  are trial export orientations, not approved printing/support decisions.

exports/*_assembly.stl and bought_envelope_*.stl
  Assembly-coordinate rendering/verification meshes. These are not additional
  print parts. Reference couplings, air line, wheels and axles are not printable
  working hardware; source or make the actual metal components separately.

exports/3mf/*.3mf
  Three GEOMETRY-ONLY review layouts. NO supports, slicing, exposure, material
  settings or toolpaths. They are not PreForm or Bambu Studio print jobs.

views/
  Actual-mesh assembled, exploded, both-side, both-end, roof, underside and
  detailed views. Inspection shading is used where it reveals small geometry.
  Lettering shown on the observed side is provisional separate artwork.

livery/
  Placement PDF/SVG, an outlined white transparent branding trial SVG, source
  trace, placement and verification JSON. The explanatory sheet is drawn at
  125% of model size; use stated dimensions. The separate trial branding SVG
  uses physical millimetres. Unreadable data and literal Speedlink are omitted.

reports/
  Engineering guide and verification report, each with editable HTML master.

records/
  Source and photo-trace evidence; component/reuse/manufacturing records;
  parameter and component CSV inventories; bought-component list; native,
  exported-mesh, GUI, fastener and donor checks; raw diagnostic history and
  complete exact triangle-pair evidence. Historical FAIL records are retained
  under diagnostic_history/resolved_diagnostics and are not final acceptance.

source/
  Reproducible builders, native primitives, exporters, layout/render/artwork
  generators and independent verifiers. See source/README.txt for execution.

standard/
  The applied BR 3D Modelling Reference Pack R01 core and railway profile text.

SHA256SUMS.txt
  SHA-256 hashes of every delivered file except the checksum file itself.
  From this folder, verify with: sha256sum -c SHA256SUMS.txt

VERIFICATION SUMMARY

PASS: 96 complete native checks; all 35 definitions valid connected single solids;
save/reopen/ordinary recompute; five measured parameter trials, restored by edits
within each working document and then saved/reopened; links; 351 component pairs;
nominal hardware/tool envelopes and service paths. Actual GUI assembled and
exploded views inspected separately. 32 STL,27-solid STEP and three 3MF files
reopened and checked. 12 raw mesh warnings were investigated: all 1,951 unique
candidate triangle pairs are exactly disjoint; all 32 mesh checks accepted within
the documented candidate-enumeration scope. No export geometry was repaired.

PASS:four carriers, four buffers and bearing coupon exactly match VBB R02;
27 retained interface values match; all 533 original donor files remain unchanged.

NOT RUN: slicing, supports, layer approval, printing, washing/curing, cured fit,
bearing fit, bench assembly and running trials. No physical hardware measured.
Exact working coupling and its rear retention remain OPEN.

MANUFACTURE AND SERVICE

Form Studio 1 / Alpha Model V1 / 50 um is a resin trial assumption; the actual material
is unconfirmed. X1C / unfilled PLA / 0.4 mm nozzle / 0.12 mm layers is the functional FDM
trial. Nominal resolution does not establish a demonstrated minimum feature.

Measure hardware and test the coupons and actual thin parts first. Keep roof
and bearing carriers removable. Cosmetic discs are stationary substitutes for
wheel-mounted prototype discs; detach the appropriate pack before lowering the
complete wheelset and carrier pair. Disc-pack attachment uses proposed removable
pad tacks, not an engineered screw/magnet fixture. See the illustrated sequence.

DONOR PRESERVATION

This is a separate project. Original VBB R02, VDA R01 and VCA R01 are unchanged.
Their files are not duplicated inside this pack. Their exact source/native hashes
and final component decisions are recorded. Do not replace a donor with this VAA.
