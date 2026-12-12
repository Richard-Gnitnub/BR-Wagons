VAA R01 — reproducible source

ORDINARY EDITING

The FCStd opens, edits and recomputes with stock FreeCAD. No source script,
custom Python proxy, donor file or font is required for native geometry.
The build source is provided for reconstruction and review, not normal edits.

TESTED ENVIRONMENT

Linux; FreeCAD 1.0.0; OpenCascade 7.8.1. CAD commands used /usr/bin/python3 with
/usr/lib/freecad-python3/lib added to sys.path. Adapt that installation path on
other systems. source_environment.json records the actual report/render versions.
No other operating system or FreeCAD version was tested.

NumPy + Pillow: 3MF layouts and CPU mesh views.
g++: compiles the mesh_renderer.py embedded C++ rasteriser in temporary storage.
ReportLab + fontTools: livery PDF and outlined SVG; PyMuPDF for rendered review.
WeasyPrint: reports from editable HTML.
Nimbus Sans Regular/Bold:report and branding fallback, not Rail Alphabet.
The font is not redistributed. make_livery.py accepts --font PATH for a recorded
replacement. The existing outlined artwork is viewable without installed fonts.

EXECUTION

Run from the unpacked VAA_R01 folder. Preserve any edited master before building:
the builder writes VAA_R01.FCStd and its new manifest in its output folder.

export QT_QPA_PLATFORM=offscreen
/usr/bin/python3 source/build_vaa.py --native-only
/usr/bin/python3 source/configure_view.py VAA_R01.FCStd \
  --evidence records/view_configuration.json
/usr/bin/python3 source/export_vaa.py
python3 source/make_layouts.py

The build supports --output-dir for an isolated reconstruction. The other tools
default to their project folder, so copy source/ into the desired project folder
before executing a complete independent reproduction there. No donor is required.

Independent verification:

/usr/bin/python3 source/validate_vaa.py
/usr/bin/python3 source/validate_vaa_exports.py
/usr/bin/python3 source/verify_fastener_provision.py
/usr/bin/python3 source/check_mesh_self_intersections.py --project .
/usr/bin/python3 source/diagnose_mesh_self_intersections.py --project .

The raw stock self-intersection check can return exit 1 for warnings. Run the
diagnoser after that result; it classifies every returned triangle pair using
exact integer/Fraction geometry and preserves raw results. A real crossing is
not waived. Consult the final status and evidence, not only the shell exit of
the raw detector. The delivered files had 1,951 disjoint candidate pairs and no
confirmed intersections. This does not prove the completeness of an independent
broad-phase intersection algorithm or establish successful slicing.

validate_vaa.py imports stock FreeCAD/Part only, not the project builder. It
touches/recomputes a saved model and uses working copies outside the project for
five actual cell-edit/restore/save/reopen trials. Master SHA-256 is checked at exit.
The recorded claims are bounded by each method and nominal hardware envelope.

Optional donor equality (requires your preserved original donor):

/usr/bin/python3 source/verify_reuse.py --donor /path/to/VBB_R02.FCStd

Read --help for supported arguments. This is a read-only geometry comparison,
not a means of importing donor components into the current file.

Presentation and documentation:

python3 source/render_vaa.py
python3 source/make_livery.py
python3 source/make_guide.py
python3 source/make_verification_report.py

The last report command requires completed final native/export results against
the current master hash. The original report already includes actual GUI and
visual inspection records; recreating an image does not repeat those checks.

NATIVE CONTROLS

Meaningful geometry is driven by the Parameters spreadsheet and saved native
features. Scale is a conversion record, not a global resizing control. The following aliases are
record-only: Scale, WireDiameter, RivetDiameter, RivetRelief, HorizontalFixingPitch,
VerticalFixingPitch, EndPostFixingDiameter, RoofEndFixingDiameter and
HeadstockRivetDiameter. The saved-expression audit identifies their lack of
geometry references; other manufacturing labels are not proof of live behaviour. Fixed topology includes two
leaves/side, three LH wells/side, seven ribs, two hoods and ten illustrative spring
bands. Count changes require deliberate source/native topology edits. The five
delivered parameter trials prove their recorded ranges only; no claim that every
combination is valid. Principal dimensions and manufacturing controls have
separate evidence categories and notes.

DISPLAY / EXPORT

Display deviation 0.01% and angular deflection 5 degrees are stored separately from
export tolerances. Export standard 0.01 mm absolute / 5 degrees; selected roof,
ventilator and buffer surfaces 0.005 mm / 2 degrees; Relative=False. The mesher receives
angles converted with math.radians. Assembly/exploded App::Links share sources;
individual exports use definitions, never presentation offsets.

LIMITS

No slicing, supports, print process, cure, physical fit, assembly or running test
is performed by these scripts. Sources and explicit inference cannot be replaced
by more mesh triangles. Update the evidence and repeat affected checks when
changing a prototype interpretation, bought component or manufacturing process.
