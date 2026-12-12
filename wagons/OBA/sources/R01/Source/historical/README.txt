BR OBA R01
Shildon production OBA 110678, Taynuilt, 3 September 1988. OO 1:76.2.

OPEN FIRST
BR_OBA_R01.FCStd is the native editable master. Open Parameters, change a
driving value and use ordinary recompute. No external builder or Python proxy
is required for normal editing. Read BR_OBA_R01_Construction_and_Verification.pdf.
93 manifest rows: 63 empty-wagon printable parts (56 resin, 7 FDM), 10 coupons, 1 optional alternative and 19 bought/wire references. Native object count: 1453. Counts follow the current manifest.

COORDINATES
Millimetres. X longitudinal, Y transverse, Z above rail. End A is negative X;
End B is positive X. Side L is negative Y and is the photographed side.
Scale is informational;
converted model dimensions drive the saved geometry.

CONTENTS
source/: native builder, helpers, exporter, independent checks and guide source.
records/: build manifest, full parameter inventory and release checks.
reports/: research/provenance, family interface, hardware and physical schedule.
exports/: assembly/individual STEP, manufacturing STL and geometry-only 3MF.
artwork/: outlined white decals, observed-side placement, guide and metadata.
views/: assembled, exploded, orthographic, interior and equipment illustrations.
references/: the supplied BR 3D Modelling Reference Pack R01 and source records.

REBUILD IN A SEPARATE DIRECTORY
Make a complete working copy before any regeneration or export. Run the
following commands from that copy so accepted R01 files remain preserved.
Use the Python interpreter matched to the installed FreeCAD libraries.
Tested project runtime: FreeCAD 1.0.0 / OpenCASCADE 7.8.1.
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_oba.py --output-dir /tmp/OBA_clean_build
Do not overwrite a working edited model with a regeneration command.
To export that separate rebuild, add --root /tmp/OBA_clean_build to the exporter.
Export: /usr/bin/python3 source/export_oba.py
Readback: /usr/bin/python3 source/export_oba.py --phase verify
Native check: /usr/bin/python3 source/verify_new_oba.py --phase baseline
Edit checks: /usr/bin/python3 source/verify_new_oba.py --phase edits
Guide: python3 source/make_guide.py
Artwork: python3 source/make_livery.py
Use each script's --help for alternate paths and detailed phases. Final report
commands and any environment restrictions are retained in the release records.

DEPENDENCIES
Normal editing needs FreeCAD only; it does not load a custom Python proxy.
Native build/check scripts use the Python interpreter matched to FreeCAD and
its Part, Sketcher and MeshPart modules. PDF rebuilding needs ReportLab and
pypdf; artwork rebuilding needs fontTools and an installed Nimbus Sans Bold
OpenType font. SVG previews use Inkscape. The CPU view renderer uses NumPy,
Pillow, a C++ compiler and Inkscape. The independent 3MF reader needs lib3mf.
See script headers and --help for platform paths and optional output controls.

SERVICING
First lift out all six inner stanchions with their attached wire hoops. Their
enlarged caps otherwise obstruct the deck: do not glue these inner pieces
permanently. Then unscrew and lift the deck with its six bolsters to reach the
carrier screws from above. Support the wagon clear of the track and lower an
axle with both carriers and its two bearings. Read the sampled removal-path
report; continuous swept volume, physical access and actual fit remain separate
checks. Determine removable retention from the cured-post coupon trials.

VERIFICATION INPUT TO GUIDE
The editable guide master is reports/guide_source.json. Optional current
release data belongs in records/guide_verification_input.json with keys:
release_status;checks[{area,status,detail}];curve_file;export_file;notes[].
Paths are relative to the project. Missing checks remain NOT RUN. Candidate
verification filenames are never promoted automatically to release PASS.

MANUFACTURING
Visible parts: proposed Form Studio 1 / Alpha Model Resin V1 at 50 micrometre
layers; compare 30 micrometre coupons if useful. Concealed chassis/carriers:
unfilled PLA on X1C, recovered 0.4 mm nozzle / 0.12 mm layer trial profile;
the reference-pack 0.2 mm nozzle / 0.08 mm layer profile is an optional trial.
Print coupons first. Settings, shrinkage and actual hardware fits remain
provisional until measured. Geometry-only 3MF does not contain supports,
exposure, toolpaths or a prepared slicer job. Hardware/wire references are not
manufacturing parts. Every clearance is labelled PER SIDE, RADIAL, DIAMETRAL
or TOTAL in the parameter and interface records.

HISTORICAL AND PHYSICAL LIMITS
Principal BR dimensions and the photographed side are supported. Exact local
sections, opposite-side lettering, hidden routes and turnover-bolster details
remain qualified. Exact individual build date is not established. Physical
printing, assembly, durability, transfers and running trials are NOT RUN.
Existing donor releases have been inspected and preserved. Bass R02 is an
OCA-derived wagon, not an OBA-derived donor. Each future conversion must be
a separate project with its own historical selection and acceptance.

The final package SHA-256 manifest identifies delivered files. Preserve this
R01 baseline and create a separately named working copy before modifications.
