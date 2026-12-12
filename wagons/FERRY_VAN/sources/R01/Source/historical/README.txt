BR FERRY VAN R01
Diagram 1/227 - B787148, visibly VJX, Willesden, 28 June 1986
OO 1:76.2 - model units millimetres

READ THIS FIRST

This is a separate native FreeCAD project. All existing VBB R02, VAA R01,
VBA R01, VCA R01, VDA R01, VEA Vanwide R02 and VGA R03 models were preserved.
The project uses BR 3D Modelling Reference Pack R01 and its Fine-Detail
Railway Models profile, with the user's resin-first manufacturing preference.

The dated photograph establishes B787148's visible VJX and red/grey condition.
Actual revenue traffic or availability on 28 June 1986 has not been established.
The selected date precedes the preferred 1987-89 window. The exact individual
UIC cross-reference, complete selected-date all-face condition and some hidden
equipment remain unresolved. The project does not silently substitute the
departmental ZSX DB787299 photographed at Hoo in 1987.

Physical printing, washing, curing, assembly fit, transfer application and
track running remain NOT RUN. Bought wheels, bearings, screw lengths and
coupling retention require measurement and physical trials. The delivered
3MF layouts are geometry only, not prepared PreForm or Bambu Studio jobs.

START HERE

1. Read reports/BR_Ferry_Van_R01_Engineering_Guide.pdf for the evidence,
   manufacturing brief, illustrated assembly, clearances, hardware, curve
   calculation, component provenance and parameter inventory.
2. Read reports/BR_Ferry_Van_R01_Verification_Report.pdf for actual measured
   digital results, inspection coverage, FAIL/NOT RUN entries and limitations.
3. Open BR_Ferry_Van_R01.FCStd in FreeCAD. This is the editable master.
4. Use the separated files in exports/resin or exports/fdm for process trials.
   Do not print REF_* bought-reference geometry.

NATIVE MODEL AND ORDINARY EDITING

The project was built with stock FreeCAD 1.0.0 / OCCT 7.8.1. Exact runtime
records are retained in records/build_manifest.json and verification records.
Ordinary editing requires FreeCAD, not the external builder or a custom Python
proxy. The saved native features and spreadsheet expressions drive the parts.

Document groups:
  00 Read first             Subject, editing, datums and limitations
  01 Native feature history  Native primitives, sketches and Boolean operations
  02 Printable components  Authoritative physical-part definitions
  03 Assembled             Linked presentation
  04 Exploded              Linked presentation
  05 Bought references     Hardware envelopes; DO NOT PRINT
  06 Trial coupons         Fit and detail trials

Coordinates: X is longitudinal, Y transverse, Z above rail. X=0 is the vehicle
centre; Z=0 is rail level. Photographed side L is -Y; end A is -X.

Change driving values in Parameters, then recompute and measure the result.
Useful controls include wheelbase, roof rise, walls, joint clearances and
bearing interfaces. Keep edits within the documented useful ranges. A passed
test at one alternative value does not establish unrestricted variation.
Scale is informational: it does not rescale the converted millimetre values.
InsideLengthPrototype and OverallWidth are also information. WireDiameter is
stock-size metadata; individual wire features have explicit 0.25/0.35 mm sizes.
The parameter inventory states each role, including paint/presentation values.
Derived controls retain their expressions. Explode changes presentation
placements only; both presentations reference the same component definitions.

Before changing the delivery configuration, save a separate copy. After an
accepted edit, verify geometry, interfaces, linked arrangements and exports.
Do not infer a fit from recompute alone.

FILE MAP

  BR_Ferry_Van_R01.FCStd       Editable native master
  source/                     Reproducible build/export/validation/render tools
  standard/                   Applied R01 reference-pack text
  reports/                    Engineering guide and verification report
  records/                    Machine-readable evidence and detailed text records
  records/donor_audit/         Actual existing-model inspection and preservation
  exports/resin/              Separate visible-part and resin-coupon STL meshes
  exports/fdm/                Separate hidden-part and bearing-coupon STL meshes
  exports/step_parts/         Individual STEP geometry at rail datums
  exports/                    Assembly STEP
  exports/assembly/           STL geometry at assembly datums for comparison
  exports/3mf/                Named, separate meshes in geometry-only layouts
  views/                      Assembled, exploded, orthographic and detail views
  livery/                     Observed-side outlined SVG/PNG artwork and proof

STL has no native unit tag: import it as millimetres. Process-folder STL parts
are centred in XY with minimum Z=0 and stated initial rotations. The assembly
STL and STEP geometry use the native rail datums. 3MF has millimetre units and
separate object identities. Its general layouts are not necessarily a single
printer plate; select and reorient parts for each actual manufacturing job.

The body/roof 25-degree tilt calculation checks an envelope with provisional
support margins against 200 x 125 x 235 mm. No supports or actual layer previews
have been generated by that calculation. See orientation_volume_assessment.json.

REGENERATION

Work in a new extracted copy of the complete project. Preserve the delivered
master and verification records as the baseline. Do not regenerate in any
accepted donor project.

Build-time dependencies:
  - A Python interpreter matching the installed FreeCAD Python module.
  - FreeCAD 1.0.0 / OCCT 7.8.1 was the recorded runtime in this workspace.
  - Part, Mesh and MeshPart modules from that FreeCAD installation.
  - Standard Python modules for the build and export tools.
  - ReportLab and DejaVu Sans fonts for source/make_guide.py.
  - lib3mf 2.5.0 Python binding for independent 3MF readback.
  - Blender, Pillow and NumPy for the optional presentation renders.
  - NumPy, fontTools, fontconfig/Nimbus Sans and the Inkscape CLI for artwork.

The scripts search common Linux FreeCAD module locations. On another system,
use an interpreter compatible with its FreeCAD installation rather than an
unrelated virtual environment. See the recorded regeneration results for the
actual executed command and outcome; source compatibility is not assumed on
untested FreeCAD releases.

From the new project directory, the native regeneration interface is:

  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_ferry.py --native-only

Restore the recorded view metadata without starting OpenGL, then read it back
and reopen the actual saved native model:

  python3 source/restore_view_metadata.py
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_view_metadata.py

The complete project includes records/view_metadata_template.zip. It contains
GUI metadata and appearance assets, not native geometry. The restore tool
checks object names/types, referenced assets and archive CRC, and proves that
every protected native document/geometry member remains byte-identical. The
readback tool checks display controls, linked visibility and geometry against
the final build manifest. These checks do not claim an OpenGL visual inspection.

Export the regenerated native components:

  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_ferry.py

Independently test the saved native document:

  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_native.py --phase all
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/audit_detail_thickness.py

Use source/configure_view.py to author fresh native view metadata when an
intentional topology/object change makes the supplied template inappropriate.
That is the GUI authoring alternative, not the normal frozen-project restore
route. It requires a suitable FreeCAD GUI environment; this workspace did not
provide a working OpenGL opening-view capture. Inspect the changed file and
rerun native/readback checks before treating it as a new accepted configuration.

Read the actual delivered exports and run the clean copied-source build:

  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_exports.py
  python3 source/validate_3mf.py
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_regeneration.py
  python3 source/make_records.py

Read source/validate_native.py and any export/readback validation tool before
running them. Validation works on disposable copies where documented. Do not
reuse an earlier PASS report as evidence for newly generated or edited files.

The saved native per-face colours approximate a red/grey boundary where one
face spans both paint areas. Exact observed-side artwork is separate SVG/PNG
and appears in the actual-mesh previews; the master does not add raised text.
Native opening-view visual inspection and GUI appearance reopen are NOT RUN.

The render generator invokes Blender in background mode. Set FERRY_BLENDER
to the actual Blender executable if it is not on PATH. Rendering is separate
from native editing and engineering validation.

  python3 source/render_ferry.py

Regenerate observed-side artwork and trace data with its stated dependencies:

  python3 source/make_livery.py

The delivered lettering is outlined and needs no font to display. Nimbus Sans
is an approximate substitute, not an authenticated Rail Alphabet font. The BR
arrow retains the established donor outline proportions with new size/position;
this artwork reuse is separate from the new physical component geometry.

Generate the engineering guide after the final manifest and required views
exist, using Python with ReportLab installed:

  python3 source/make_guide.py --engineering

The verification PDF requires explicit checks from completed validation.
After refreshing and reviewing the validation records and final view review,
consolidate those results before generating the report:

  python3 source/make_verification_record.py
  python3 source/make_guide.py --verification-json records/report_verification.json

Do not carry an old visual-review PASS into changed render geometry without
reviewing the new views. The PDF generator does not create PASS entries from
file presence. Its auxiliary
brief and curve record can be regenerated without producing PDFs:

  python3 source/make_guide.py --auxiliary-only

MANUFACTURING AND SERVICE

Target visible parts: Formlabs Form Studio 1. Alpha Model Resin / 50 micrometre
layers is a compatible candidate; the actual user resin and profile remain
unconfirmed. Hidden floor/carriers use an X1C FDM trial. Print the supplied
coupons before committing the main body, roof or hardware seats.

Retention: four M1.6 body/floor screws into four captive nuts; four M1.6 carrier
screws; two M1.6 brake-pack screws; four 3 x 1 mm magnets in two roof/body pairs.
There are ten M1.6 screws in total. Two bought wheelsets and
four bearings need actual cone/endplay measurement. Two bought screw couplings
need a compatible retained tail/keeper. Fixed frame and small fitting joints
use accessible adhesive faces; the air and vacuum packs each have a removable
screw, while not every small detail is screw-retained.

Lift the roof for service access. Support the wheelset, release both bearing
carrier screws for that axle and lower the wheelset with both carriers.
Removing the body/floor screws gives wider access. Do not handle the wagon by
springs, handbrake levers or ferry lugs.
The design provides this access route; physical assembly and service trials
have not been performed.

SOURCE AND RIGHTS NOTES

The original BR 1/227, E468 and VJ002A sheets were actually inspected. The
published MRC Annual 1985 article and DN 31002 production drawing were only
located as references, not inspected. The project cites original URLs and
page numbers; it does not bundle full copyrighted photos or scanned books.

The standard, donor audit, prototype record, manifest, measurement records and
final checksums retain the reasoning. Check the package's checksum manifest
before relying on a copied or edited file as the delivered configuration.
