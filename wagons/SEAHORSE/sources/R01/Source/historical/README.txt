SEAHORSE DC112040 - R01
BR 3D Models | 24 November 2026 | OO 1:76.2 | model mm

OPEN FIRST
Seahorse_DC112040_R01.FCStd is the editable master. It contains the shared
component definitions and both linked arrangements. Open the Guide PDF for
the evidence, part divisions, controls, assembly sequence and verification.
The Exploded.FCStd companion contains the same complete native construction
and opens with the body exploded. Changes made to one file do not automatically
update the other file: each is a self-contained alternative starting view.
Within either file, its assembled and exploded links share the same sources.

WHAT IS BUILT
23 physical components: accepted OCA T05 frame, two axle carriers, four
spring/axlebox bearing holders, two solebars and two high ends; two new low
fixed sides, plain removable floor, four hydraulic buffers, two handbrake
lever/guide assemblies, two dummy drawhooks and an inferred reservoir.
Purchased wheelsets and hardware appear as reference envelopes only.

The low fixed sides have ten individually positioned intermediate ribs and
eleven bays. Native geometry uses constrained sketches, pads, turned solids,
expressions and Boolean features. Ordinary edits need no external builder or
custom Python geometry proxy. No source mesh is required to open the model.

EVIDENCE
Construction standard: BR 3D Modelling Reference Pack R01; its fine-detail
railway profile is adapted to Formlabs Form Studio 1 resin printing.
Prototype: DC112040, Bristol East, 24 July 2007, Martyn Read photographs.
Paul Bartlett's Seahorse album and credited DC112042 thumbnail corroborate
class configuration. Full-size Bartlett photographs were unavailable; they
were not used to claim fine traced measurements.
Original BR OC001A supplies retained frame, floor, end and buffer dimensions.
Completed_Brief.txt and Prototype_Evidence.txt record sources and limits.

EDITING
Use the yellow cells in the Seahorse spreadsheet, then recompute.
LowSideHeight is 6.5 mm; SideWall is 0.5 mm and thickens inwards; ten RibXX
controls hold the approximate photographic stations. FloorEdgeGap is 0.1 mm
PER edge. SideEndGap is 0.15 mm at EACH end. Buffer pins have 0.2 mm DIAMETRAL
clearance within the inherited pilot holes. FloorThickness is 0.6 mm nominal;
increasing it raises the floor top because the deck support plane stays fixed.
Parameters_Seahorse.csv lists controls, cells and useful ranges.
The old Parameters sheet also retains historical OCA door fields. Those do
not all act on the new fixed sides. Keep the accepted running-gear controls
unless deliberately changing the mechanical interfaces.

MANUFACTURING FILES
STL/: one closed component per file, all dimensions in mm, translated into
positive XYZ. The orientation is an initial geometry orientation, not a
supported resin printing instruction.
Parts.3mf: all 23 named mesh components, millimetre units, geometry-only layout
inside 200 x 125 x 235 mm. It has no supports, material settings or printer
job data. At least 3 mm separates XY bounding boxes. Tilt and supports may
require several jobs or a different layout.
STEP: 23 final physical components in assembled positions; no native history.
The fine mesh uses 0.005 mm absolute linear deflection and 2 degrees angular
deflection, Relative=False. The target is not a measured global surface-error
bound or a statement of printer accuracy.

PRINT AND ASSEMBLY BASIS
Form Studio 1's manufacturer envelope is 200 x 125 x 235 mm. Alpha Model at
50 micrometre layers is a proposed starting profile, not a claimed validated
job or an assumption about the resin you own. Use the actual material profile
in PreForm. The functional frame and carriers remain separate for FDM if
desired. Retain bought metal wheels, bearings and fixings.
Leave the floor loose for screw access. Buffers and drawhooks are static
appearance parts. Use suitable metal operational coupling components.

VERIFICATION
See Validation_Record.txt for the readable record and the JSON files for
measured evidence. 23 final parts are valid single solids; 210/210 sketches
are fully constrained. All 11 retained physical components are geometrically
unchanged. Representative geometry/thickness and presentation edits, restore,
reopen, linked propagation, new-part collision checks and actual mesh readback
passed. The 23 STLs contain 449,596 triangles, all closed, consistently wound
and singly connected. Strict lib3mf readback passed without warnings.

KNOWN LIMITS
Low-side height: about +/-0.8 mm. Rib stations: about +/-1.5 mm longitudinally.
Small fitting sections, far-side arrangements, plain-floor finish and hidden
reservoir detail remain inferred. The functional flat deck and removable
running mechanism are accepted model engineering adaptations. Complete disc-
brake calipers, actuators, rods, air pipework, operational coupling links and
hoses are not reproduced. Neutral colours do not certify livery or weathering.
PreForm slicing/supports, curing distortion, bearing/assembly fit, rolling and
curve negotiation are NOT RUN. No FreeCAD OpenGL visual check was available;
saved view properties/cameras and actual exported-mesh renders were checked.
Native tests used FreeCAD 1.0.0. FreeCAD 1.1.4 has not been tested in this task.

REPRODUCTION
Keep this directory intact. Use a copy to preserve the delivered checkpoint.

1. Build native conversion and exports:
   /usr/bin/python3 build_seahorse.py
   Or, in FreeCAD's Python console:
   import runpy
   runpy.run_path('/your/path/build_seahorse.py')

2. Save GUI properties and both opening views:
   QT_QPA_PLATFORM=offscreen /usr/bin/python3 finish_views.py
   A normal FreeCAD GUI session can also execute that script.

3. Audit/export the geometry-only 3MF:
   python3 export_3mf_and_check_meshes.py

4. Render exact meshes:
   blender -b --threads 4 --python render_seahorse.py -- --scene-json render_scene.json --output-dir renders --width 1600 --height 960 --samples 64 --tight-crops

5. Republish the guide/preview:
   python3 make_guide.py

Build requirements: FreeCAD/Part/Sketcher/MeshPart. Tested on FreeCAD 1.0.0,
Python 3.13.5, OCCT 7.8.1. Linux module search paths are included in the script.
Mesh audit/layout: NumPy, SciPy, lib3mf 2.5.0, Matplotlib.
Presentation: Blender 4.3.2, Cycles CPU. Guide: ReportLab, Pillow and DejaVu Sans.
The source FCStd contains the preserved native OCA construction. The original
trim script is retained as a provenance record of extraction from T05; its
historic source paths are not needed for ordinary editing or the rebuild above.

PROVENANCE
The accepted OCA source study includes the user-supplied PJD1974 private-use
model. The original provenance text remains in source/. This pack does not
assert permission to redistribute those source-derived shapes publicly.
Photographer images are linked and credited, not redistributed as standalone
files. The geometry study drawing is original analytical linework.
