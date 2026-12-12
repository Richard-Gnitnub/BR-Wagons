BASS DC112006 - R01
===================
OO 1:76.2; all model dimensions millimetres.
Prototype condition: ZDA Bass DC112006, Mossend, undated Tom Smith photograph.

START HERE
Bass_ZDA_R01.FCStd is the editable master. It contains native construction,
assembled links and exploded links. Ordinary edits need FreeCAD only, not the
builder or an external Python proxy. Change yellow cells in Bass or Parameters,
then recompute. Parameters holds the accepted OCA T05 controls; Bass holds the
new fitting controls. Each arrangement links the same component definitions.

Bass_ZDA_R01_Exploded.FCStd is a self-contained opening-view copy. It also has
both linked arrangements, but it is not a live external link to the master.
Use the master for design changes and regenerate the companion/exports.

WHAT WAS PRESERVED
All 22 accepted OCA T05 physical components: chassis/deck, fixed and rocking
cassettes, four integrated spring/bearing holders, two removable sideframes,
six closed steel doors, four stanchions, two integrated high ends/headstocks,
and the lift-out timber floor. The corrected 1298 mm prototype floor datum,
6320 mm wheelbase, bearing interfaces and fastening provisions remain intact.
The doors/catches are static closed-assembly parts, not operating mechanisms.

WHAT WAS ADDED
Four hydraulic buffer appearance parts; two photograph-led curved handbrake
and guard/grip assemblies; two dummy drawhooks; air reservoir and straps;
two swept air hoses/cocks; one approximate underfloor distributor enclosure.
Four optional wire end-fitting references are visible in the model but are
not STLs. Their type/positions are less certain than the main body geometry.

FILES AND MANUFACTURE
STL contains 34 separate physical components, translated to positive XYZ.
These files have no resin supports or printer-specific settings. Source model
coordinates remain in render_meshes and STEP for assembled inspection.
Geometry-only 3MF layouts are packing aids, not validated Formlabs print jobs.
STEP contains the 34 manufactured solids only, not bought wheelsets/hardware
or optional wire fittings. Native feature history is in FCStd, not STEP/STL.

Form Studio 1 / Alpha Model Resin V1 is the intended visible-part process.
Start with the manufacturer's 50 micrometre profile for trials; 30 micrometre
is available for fine parts. No blanket shrinkage compensation is applied.
MainFrame, FixedCarrier and RockingCarrier retain the functional FDM option;
choose material against actual running/fit demands. Other inherited parts
combine fine appearance with mechanical interfaces, so do not assume a
cosmetic resin automatically qualifies bearing or screw performance.

Individual parts fit the nominal 200 x 125 x 235 mm build envelope. Supports,
raft clearance, peel loads, cure distortion and practical layout still need
PreForm assessment. Keep supports off visible door faces, top rails and caps.
The 0.18 mm hinge tails, 0.214 mm post blades and embossed 0.13 mm chain relief
are specifically unqualified fine details. Door skins are 0.5 mm, ends 0.6 mm.
The loose floor is 0.6 mm; grooves leave 0.48 mm locally. Check the cured parts
before permanent assembly. No physical print, fit or running result is claimed.

ASSEMBLY
See Hardware_and_Fit_Notes.txt for quantities, screw lengths and inherited
bearing assumptions; Parts_Index.txt maps all 34 STL filenames.
1. Fit the inherited holders/bearings and fixed/rocking cassettes using the
   original hardware. No new bearing-fit decision is imposed by this revision.
2. Install removable sideframes, then the two integrated ends.
3. Dry-fit the six closed door leaves and four stanchions on the drawing datums.
4. Fit separate buffer, drawhook, brake and pneumatic appearance modules.
5. Keep the timber insert loose to expose the six recessed deck fasteners.
6. Paint/transfer the DC112006 details. Lower body fittings and buffer beams
   below the finished-floor line are dark in the selected photograph. Add optional wire end fittings only
   after comparing the paper guide and dry-fitting the actual end.
For disassembly, lift the floor first; remove sideframes before axle cassettes.
Dummy resin drawhooks/buffers are static. Use bought metal working couplings
for train loads. No new NEM coupling fit or minimum running radius is claimed.

EVIDENCE LIMITS
BR OC001A/retained T03-T04 datum record and corrected T05 audit supply the
principal dimensions. The older 1288 mm floor transcription is superseded. The Mossend picture
supplies Bass appearance and relative positions; it is not a dimensional
survey. Main photo: Tom Smith, hosted with permission by Martyn Read.
Paul Bartlett's requested OCA/Bass gallery text was accessible, but individual
photographs were not. No detail is falsely attributed to an unseen image.
Opposite-side detail, hidden brake discs/plumbing, the exact buffer type and
the photograph's date remain unresolved. Two small route-stencil numeric
codes remain uncertain; see the source ledger before making transfers.

REPRODUCING THE DELIVERABLE
Tested: FreeCAD 1.0.0 / Python 3.13.5 / OCCT 7.8.1; Blender 4.3.2.
The builder uses source/OCA_T05_Accepted_Native_Source.FCStd, the accepted
native source rather than a frozen mesh. source/oca_rebuild preserves the
original T05 construction modules for provenance and regeneration.

Use a copy of the package when rebuilding. From a Python interpreter that
can import FreeCAD, Part, Sketcher and MeshPart:
  python3 build_bass.py
For a native-only rebuild set BASS_BUILD_ONLY=1; then run export_bass.py.
In a FreeCAD GUI Python console, an equivalent build can be started with:
  import runpy
  runpy.run_path('/absolute/path/build_bass.py')
The normal GUI presentation script is finish_views.py; run it inside
FreeCAD or with a working desktop OpenGL context. The headless environment
could save the first presentation but stalled when reopening visible 3D views.
The final paint-only correction therefore used:
  /usr/bin/python3 update_persisted_paint.py
This bounded updater requires existing native GUI data. It verifies the
FreeCAD MaterialList v3 mapping before altering diffuse RGB bytes, and
preserves every non-colour member. It is not a model geometry dependency.
Final saved-data verification uses:
  /usr/bin/python3 verify_export_views.py
This independently decodes native material/XML data and reopens geometry
headlessly; it does not claim an OpenGL visual test.
The build/export scripts also run clean_stl_rounding.py (numpy required).
This removes only exact duplicate-vertex float32 triangles, preserving every
remaining facet byte. The delivered centre doors each needed two such facets
removed; a complete topology audit followed. The cleanup log records hashes.
Then run export_3mf_and_check_meshes.py with the ordinary Python environment
(numpy, scipy and lib3mf). render_bass.py uses Blender CPU Cycles and exact
exported mesh triangles. It does not add bevels, subdivision or smoothing.
See the guide and validation records for commands, actual results and limits.

SOURCE RIGHTS
The accepted OCA study used the user's PJD1974 reference with private-use
provenance. This pack does not assert a public/open-source redistribution
licence for that source-derived work. Photographer images are not included;
source links and original analytical linework are provided.

PAINT DISPLAY
The renders use an object-coordinate height shader for the dark paint below
the finished-floor line, without splitting or changing any triangle. Native
FreeCAD face colours tint only faces entirely below that height. A face that
spans the paint line remains grey in FreeCAD; this avoids triangular colour
patches and is a display approximation, not a geometry difference.
