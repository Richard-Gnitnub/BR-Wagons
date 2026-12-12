HAA HOPPER R02
BR 3D Models | 24 November 2026 | OO, 1:76.2

START HERE

HAA_Hopper_R02_Build_Guide.pdf explains the evidence, corrected detail,
matching before/after views, assembly, native controls, retained coupon and
actual R02 verification results. BUILD_BRIEF_AND_SOURCES.txt retains the
completed brief and source register, including the Formlabs printer and
proposed resin-profile basis. The model is an unnumbered, photo-informed standard open HAA.
Its visible guard pattern follows 350380 and 355613 in 1991; the complete
wagon is not claimed as one exactly dated, drawing-verified individual.

The BR 3D Modelling Reference Pack R01 and its fine-detail railway profile
govern construction and verification. The user's request for resin printing
overrides the profile's Bambu X1C/FDM process defaults. This pack is for
Billy's Formlabs Form Studio 1, with its published 200 x 125 x 235 mm build
volume. Alpha Model Resin at 50 micrometre layers is a proposed starting
profile; actual resin choice and model-specific results remain unconfirmed.
Nominal component fit does not qualify a tilted, supported PreForm layout.
All CAD dimensions are model mm.

WHAT R02 CHANGES

- Handbrake fulcrum moved from the centre to |X|13.5, Z6.0. The blade follows
  a low dogleg at |X|21.5, Z5.5, rises to |X|47.8, Z13.0 and ends in a short
  handle at |X|51.5, Z13.0. Rack centre |X|48.0.
- Fulcrum-to-tip X span reduced from 48.5 to 38.0 mm: 21.6%, approximately
  22%, shorter. This describes longitudinal span, not bent centreline length.
- Brake blade section is 0.55 mm through Y and 1.0 mm in the side view.
- Two main V-hangers per side replace three repeated forms. A separate
  cosmetic central strip represents the visible neighbouring member.
- Four side laps at X=-20.1,-6.7,+6.7,+20.1 replace six; three lower ribs at
  X=-23,0,+23 replace four. Lower face flanges and two horizontal body rivet
  rows at Z38.5 and Z26.6 add the observed sheetwork detail.
- Original-1991 rounded inboard and wider rectangular outboard guards replace
  the duplicated small covers. Pivots |X|11.5 and 39.2, Z17.2; nominal adopted
  outlines 7.8 x 4.7 and 8.6 x 4.5 mm. Opposite side is handed by inference.
- Tapered rod relief and longitudinal rods sit on thin solebar facings over
  the retained structural chassis web. The photos do not prove open-through
  depth everywhere. The backing web is a deliberate print allowance.

Five physical source definitions change: hopper/cradle, the two operating
assemblies and the two handbrake assemblies. The component inventory remains
21 printable parts and two non-printing wheelset references. Core shell,
chassis, body locators, suspension and bought-hardware interfaces are retained.
Current R02 preservation evidence records the actual comparisons.

MAIN DELIVERABLES

HAA_Hopper_R02.FCStd
  Authoritative editable master. Open in standard FreeCAD 1.0 or a compatible
  later version. Normal editing needs no third-party workbench or Python
  feature proxy. The supplied STL remains a hidden comparison reference.

STL/
  21 physical wagon parts, one per source definition. Import as MILLIMETRES
  at 100% scale; STL carries no unit declaration. Parts retain assembly
  coordinates. Position, tilt and support them in PreForm before slicing.

HAA_R02_Assembly.step
  Exchange geometry: 21 physical source solids, excluding display links and
  non-printing wheel references.

HAA_R02_Geometry_Assembly.3mf
  Millimetre geometry-only assembly: one object/build item per printable
  source. It supplies no supported layout, exposure or validated resin job.

coupon/
  The exact unchanged R01 eight-file coupon set: native master, receiver and
  male-gauge STLs, guide, preview, builder and original validation records.
  These are retained historical results, not new R02 physical tests. Print
  the coupon first with the intended resin, orientation and wash/cure process.

previews/ and preview_reference/
  Actual R02 STL renders and two labelled bought-wheelset envelopes.
  Wheelset meshes are REFERENCE ONLY; do not print them as wheels. The brake
  comparison is derived linework, not a rendering of a physical print.

baseline/
  Exact R01 native master/components, matching side-view render and retained
  wall_samples.json. These establish the accepted revision baseline. They
  are clearly separate from the current R02 manufacturing files.

evidence/
  Original main-envelope tracing plus the R02 brake and detail measurement
  records. External photographs are linked in the brief, not bundled.
  Pixel picks, calibration assumptions and uncertainty remain explicit.

validation/ and export_validation.json
  Actual R02 native, preservation, measured edit/restore, linked-view,
  interference, reopen, display-setting and export-readback records.
  Historical wall/coupon evidence is labelled. Consult each record's scope.

source/
  Reproducible original/revision builders, suspension, export, validation,
  rendering and report utilities. Normal edits use the saved master.

standard/ and upload/
  The original three reference-pack text documents and unchanged supplied
  STL. Supplied STL SHA-256:
  79182af5b5cc18a5386f5859d77a8539738fe5544d8bb67fcb7200f058f9b235

KEY DIMENSIONS AND ALLOWANCES

Wheelbase 73.000; headstocks 105.000; buffer faces 118.667.
Top sheet length 100.000; nominal sheet width 33.500.
Nominal rim Z42.500; cap top Z42.800 above the rail datum.
The protected R01 physical envelope is 118.667 x 35.000 x 40.050, with Z from
2.750 to 42.800. Current exported bounds are recorded in export_validation.
Exported component height is not rail-to-rim height.

Body tabs 3.00 x 2.00 with 1.20 engagement; socket openings 3.30 x 2.30 give
0.15 clearance PER SIDE. Wall 0.80 is a profile offset. Retained R01 normal
probes measured 0.654-0.800 at ten selected points on the protected shell;
this is not a new R02 wall scan or a global minimum. Rivets 0.26 diameter /
0.12 relief; grabs 0.35 diameter. Fine details require a resin trial.

NATIVE EDITING

Open Parameters, edit a suitable value in column B and recompute. R02 adds
BrakePivotX/Z, BrakeKneeX/Z, BrakeRiseX, BrakeHandleX/Z, BrakeRackX,
BrakeBladeWidth, BodyPanelPitch, LowerRibX, DetailRodDiameter, NearGuardX,
FarGuardX and GuardPivotZ. BrakeLeverThickness is now 0.55 mm. The parameter
inventory supplies all saved controls and their evidence basis.

R02 representative edit tests are listed in its own validation record.
R01's separate historical tests of BodyLength, Wall, FitClearance, Wheelbase,
RivetDiameter and ExplodeGap have not been relabelled as new R02 tests.
Scale is descriptive; editing its number alone does not rescale the model.

Assembled_View and Exploded_View use App::Links to the same definitions.
Hide one before showing the other. ExplodeGap controls presentation spacing.
Keep Native_Construction and Supplied_STL_Reference_Only hidden normally.
Export physical source definitions, not their linked display copies.

ASSEMBLY AND QUALIFICATION

Use the illustrated sequence: coupon first; clean separate parts with doors
removed; measure and trial actual wheels/axles/bearings before bonding the
four suspension carriers; dry-fit all four body tabs together; fit exterior
fittings; add doors/grabs after cleaning access is no longer needed.

Brake-coordinate uncertainty is about +/-1.5 mm in X and+/-0.8 mm in Z.
The traced top dimensions retain approximately +/-2 mm uncertainty; shell
width is estimated +/-1.5 mm. Guard detail is about +/-1 mm and rib X about
+/-2 mm. Central rigging depth, concealed mechanisms, exact body condition
and top ties remain unverified. Readable drawing pixels were not obtained.

Native viewport visual inspection, resin-process selection, PreForm
slicing/supports/drainage, physical resin survival, fit/strength, paint
survival and running tests remain NOT RUN. Matching CAD renders show the
exported geometry; they do not establish a successful physical print.

The 12.5 mm wheel envelope, 26 mm axle envelope and 2.05 mm bearing seat remain
provisional. Select and measure actual wheels, axles, bearings and couplings
before final bonding. Check back-to-back, buffer/coupling height, mass and
curves. Fixed cosmetic door/brake detail provides no working brake or
unloading mechanism. Full concealed pipework is not represented.

REBUILDING (OPTIONAL)

Tested native runtime: FreeCAD 1.0.0 / Open CASCADE 7.8.1 / Python 3.13.5.
The Debian library path in the scripts is only a fallback. Use a matching
FreeCAD Python environment or adapt that path. No rebuild is needed for
ordinary editing of the saved native master.

From the extracted package root, with FreeCAD modules available:
  /usr/bin/python3 source/revise_haa_r02.py

The revision builder finds baseline/HAA_Hopper_R01.FCStd and its adjacent
components.json. HAA_R01_BASE can select another explicit baseline file;
HAA_OUTPUT_DIR selects the output folder. Its default writes a new copy to
output/HAA_Hopper_R02, leaving the delivered root master unchanged.

source/build_haa.py and source/suspension.py retain the original reconstruction
provenance. That original builder creates R01, not the delivered R02. Keep
upload/Smashing Inari(4).stl at the package root when reproducing R01.

R02 export command:
  /usr/bin/python3 source/verify_exports.py HAA_Hopper_R02.FCStd --manifest components.json --out output/R02_reexport --prefix HAA_R02 --explode-factor-property Parameters.ExplodeGap

Source components.json stores explode factors; the export manifest stores
actual millimetre offsets. Read source/EXPORT_TOOLS_README.txt for methods.
The PDF utility needs ReportLab/Open Sans and the current records/previews;
tracing needs NumPy/Matplotlib. These are not ordinary FreeCAD dependencies.

RELEASE IDENTITY

FILE_MANIFEST.json inventories packaged files and SHA-256 hashes. Only one
current R02 master sits at the root; the explicitly labelled R01 baseline is
retained separately. Backups and disposable validation copies are omitted.
A CAD pass never replaces an unperformed print, fit or running check.
