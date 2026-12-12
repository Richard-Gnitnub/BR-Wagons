BASS DC112006 - R02
===================
OO 1:76.2; all model dimensions millimetres.
Prototype condition: ZDA Bass DC112006, Mossend, undated Tom Smith photograph.

START HERE
Bass_ZDA_R02.FCStd is the editable master. It contains native construction,
assembled links and exploded links. Ordinary edits need FreeCAD only, not the
builder or an external Python proxy. Change yellow cells in Bass or Parameters,
then recompute. Parameters holds the accepted OCA T05 controls; Bass holds the
new fitting controls. Each arrangement links the same component definitions.

Bass_ZDA_R02_Exploded.FCStd is a self-contained opening-view copy. It also has
both linked arrangements, but it is not a live external link to the master.
Use the master for design changes and regenerate the companion/exports.

WHAT THIS REVISION CORRECTS
Six door solids: exterior skin datum separated from the 0.50 mm manufacturing
wall, which now thickens inward. Deeper open ribs retain the 33.727 mm maximum
body width; shaped upper tips, folded rail section, hinge eyes/pins, oval
chain relief and distinct attachments replace the flattened R01 treatment.
Four post solids: native receiver/clamp relief added to the retained roots.
Two handbrakes: two lower white bars, separate upper grip with upturned end,
and a short curved crank ending at a rounded pivot. R01's long free tail and
extra bars were an incorrect photographic interpretation.
The visible crank boss has no reconstructed inboard pivot shaft/support or
operating linkage. This is an incomplete mechanism, retained as an explicit
limitation rather than claimed as a complete photograph-matched assembly.
The floor insert is 0.80 mm narrower, 30.955381 mm overall, so it can lift
straight out through the reinforced walls. Its thickness, grooves, length
and the inner coordinates of all four post notches remain as before; the
inward edge trim makes those notches shallower. The complete removal
envelope clears the doors/posts/ends by at least 0.10 mm in native geometry.

WHAT WAS PRESERVED
The 21 unaffected R01 physical parts retain their geometry: frame/deck, axle
cassettes, four spring/bearing holders, sideframes, end/headstocks,
buffers, drawhooks and pneumatic fittings. The four original post roots
remain inside the revised receiver assemblies. Principal body stations,
0.08 mm closed-door seams, 1298 mm floor datum and all bearing/hardware
interfaces remain unchanged. Doors and catches remain non-working.

FITTINGS CARRIED FORWARD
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
The approximately 0.18 mm hinge straps, 0.214 mm post blades and supported 0.12 mm oval-chain borders
are specifically unqualified fine details. Door walls are 0.50 mm thick above the rebate; end sheets remain 0.60 mm.
Upper internal width is 31.155 mm. The nominal 31.955 mm inner-door plane
remains at the rebated seat. The floor has 0.10 mm clearance to the upper
wall faces and post notches; it has 0.50 mm to the locally rebated wall face.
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
The reconstruction is isolated from R01. Work on a copy. First run
  /usr/bin/python3 rebuild_side_baseline.py
This opens source/OCA_T05_Accepted_Native_Source.FCStd, rebuilds only the
affected door definitions, adds receiver relief to the original post roots
and separates the inherited seat/end width from print-wall thickness.
It writes source/OCA_T05_Side_Corrected_R02.FCStd, preserving protected parts.
Then run
  BASS_BUILD_ONLY=1 /usr/bin/python3 build_bass.py
  /usr/bin/python3 export_bass.py
Ordinary edits in the finished FCStd do not need these scripts.

The headless pipeline applies checked persisted GUI templates and regenerated
face colours, then independently decodes the saved data. This is not an
OpenGL visual test. The companion exploded file is an opening-view copy.
The mesh records distinguish exact-degenerate facet cleanup from a bounded
correction of microscopic top-rail boundary loops caused by export precision.
The latter records the maximum vertex displacement and actual topology
checks; it does not alter the native model. Tiny sealed hinge-bore voids
were corrected separately in the native non-working joint before export. Export/3MF checks and renders use the resulting files.
See Pipeline_R02.txt and the machine-readable reports for the tested order.
R01's detailed-side visual assessment and long-crank trace are superseded;
the historical records are retained under source with R01 labels.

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
