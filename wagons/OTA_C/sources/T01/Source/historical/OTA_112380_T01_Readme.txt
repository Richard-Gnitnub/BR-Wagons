BR 3D MODELS — OTA 112380 T01
Native OCA-to-OTA conversion, OO 1:76.2
24 November 2026

THE MODEL

This is a separate OTA derivative of the accepted OCA T05. It represents the
nine-position OT001C timber-wagon arrangement, using OTA 112380 in Thames Board
blue at Taynuilt on 30 August 1987 as the principal photographic reference. An
empty view of the same wagon at Mossend on 20 February 2012 reveals the sockets,
winches and inner end face. The later wagon has missing stakes and weathering;
this model uses the full diagram arrangement and does not claim that the loaded
1987 view independently exposes every far-side stake.

The OCA files remain unchanged. The derivative carries forward the native
frame architecture, fixed/rocking axle carriers and suspension. It removes
the six drop doors, four door posts and obsolete folded hinge cleats. New
native features supply extended ends, eighteen removable stakes, eighteen
braced sockets, sixteen strap winches, a notched timber floor, four hydraulic
buffer exteriors, two static screw couplings and one observed-side handbrake.

OPEN FIRST

OTA_112380_T01.FCStd is the editable master and opens assembled.
OTA_112380_T01_Exploded.FCStd opens the linked exploded arrangement. It contains
the same complete feature definitions, so it does not require another file.
Treat the assembled file as the master for subsequent edits; the exploded file
is a separate self-contained snapshot and does not synchronise after you edit
the other file. Within each document, its exploded links follow the source
parts through ordinary recompute.

OTA_112380_T01_Preview.png shows the assembled geometry.
OTA_112380_T01_Detail.png shows the end, socket/winch and handbrake detail.
OTA_112380_T01_Exploded_Preview.png identifies the component divisions.
The raw orthographic, interior and detail renders are also included.
These are renders of the actual exported CAD meshes, with illustrative colours.
No extra geometry, livery lettering, weathering or timber load was added for
the pictures.

The STL folder holds 39 individual physical components in initial fabrication
orientations, translated to Z = 0. OTA_112380_T01_Parts.3mf contains the same 39
meshes as separate objects on one geometry-only layout. It contains no printer,
filament, process or support profile. OTA_112380_T01.step contains all 39 resolved
solid components in assembled coordinates; it is an exchange model, not the
native feature history. Bought wheels and fixing envelopes are excluded from
the physical-part exports.

DRAWING DATUMS

Coordinates: X along wagon; Y across; Z above rail top. Origin is the wagon
centre on the rail plane. End A is negative X, end B positive X. Left is negative Y.
The reference photograph's near end is assigned negative X as a convention;
the physical prototype A/B identity has not been established.

Dimension                         Prototype mm       Model mm
Wheelbase                              6320           82.93963
Length over headstocks                10450          137.13911
Length over buffers                   11490          150.78740
Inside length between ends            10438          136.98163
Maximum end height above rail          3658           48.00525
Width over end body                    2435           31.95538
Flat top width of end                  1524           20.00000
Overall width                          2621           34.39633
Finished floor height                  1288           16.90289
Buffer centre height                   1060           13.91076
Buffer centre spacing                  1714           22.49344
Buffer head diameter                    457            5.99738

Stake X stations in prototype millimetres:
-4550, -3550, -1850, -850, 0, 850, 1850, 3550, 4550.
Both sides follow this exact dimension chain. The 16 winches use the diagram's
adjacent-to-socket pattern; their 300 mm offsets are traced estimates.

The original OCA sheet reads 1298 mm floor height, whereas OT001A/B/C read 1288 mm.
Both readings were visually checked; the reason for the 10 mm difference is
unknown. This separate OTA uses 1288 mm, lowering its inherited deck datum by
0.131234 mm in OO. It is not a claim that the conversion physically lowered the
floor. Use the matched OTA parts together rather than mixing frame/end revisions.

Neither 2435 mm over the end nor 2621 mm overall is a dimensioned timber-floor width.
The model retains the OCA floor-width basis and adds local recesses around the
new sockets. The inherited 2570 mm headstock width remains a separate datum.

EVIDENCE AND ESTIMATES

The original BR OT001C Issue 1, Lot 4014 diagram explicitly identifies OC001A as
the donor. It controls the dimensions above, nine stake stations and 16 winches.
It is a general arrangement, not a fabrication drawing of every steel section.

The dated photographs support the retained lower OCA end joint, angled upper
extension, two outer intermediate uprights, plain inner end face, parallel-sided
stakes, triangular socket cheeks, thin longitudinal winches and visible handbrake.
The final socket height 3.8 mm and gusset run 3.0 mm follow a registered photographic
comparison; each remains uncertain by roughly 0.5 mm at model scale. Shoulder
height 3000 mm and stake-top height 3150 mm are estimates, distinct from the labelled
3658 mm end height. Stake sections, framing depth, winch sizes, hydraulic housing
profile and static coupling details also remain inferred/model-adapted.

No acquired photograph provides a reliable elevated empty-deck survey. Plank
direction/pitch remain provisional, carried from the supplied OCA model. No
unverified EXTE bolster system has been transplanted from OT001B. The absence
of extra modelled bolster beams is not proof that 112380 never carried any.

Only the observed negative-Y handbrake detail is included. Its guide position
is estimated at+400 +/-200 prototype mm using the nine stake stations. A simple
open guide slot replaces unresolved perforations. Hidden air/disc brake gear,
pipe routing and an undocumented opposite-side arrangement remain unfinished.

NATIVE EDITING

Open Parameters and change the yellow input cells, then recompute. Green cells
derive from them. Some grey legacy mechanism controls are retained for context;
the notes identify inactive aliases. Ordinary edits require no builder, mesh
replacement or custom Python geometry proxy. The graph has 208 sketches,
of which 208 report fully constrained in the delivered document.

Useful current controls:
PrototypeOTAEndTop =3658 mm: raises the new end top independently of the retained
OCA joint. A change to 3734.2 mm was tested and raised the ends by exactly 1 mm in OO.
OTAEndWallThickness =0.6 mm: native end skin. A 0.7 mm trial was tested and restored.
PrototypeOTAEndShoulder =3000 mm and PrototypeOTAStakeTop =3150 mm: photo estimates.
OTAStakeWidth/Depth =1.2/0.9 mm: model rectangular stake section.
OTASocketHeight =3.8 mm; OTAGussetRun =3.0 mm: final photographic proportion controls.
OTAStakeSocketClearance =0.10 mm: TOTAL pocket allowance, not per-side clearance.
FloorSocketClearance =0.10 mm: PER-FACE floor-to-socket recess allowance.
FloorPlankPitch =3 mm and FloorGrooveDepth =0.12 mm: provisional timber detail.
PrototypeOTAHandbrakeGuideX: photographic position control, if changing the detail.

The tested end height/thickness changes propagated into the exploded links and
restored successfully before a clean reopen. This proves those representative
edits, not every possible parameter combination or another scale. Keep 1:76.2
for this release; substantial section/scale changes need another geometry review.

ASSEMBLY AND MANUFACTURE

The starting application profile is the OG fine-detail railway profile: X1C,
0.2 mm nozzle and 0.08 mm layers. Material remains unspecified. No slicer or physical
print was available for this build; orientations and small features require
checking with the chosen material/process. The files are a verified CAD study,
not a print-qualified kit or a certified running mechanism.

1. Assemble the inherited fixed/rocking mechanism and removable sideframes using
   the established OCA/T05 interfaces. The bearing settings were not redesigned
   or retested. Bought wheelsets and fasteners in the native view are schematic
   reference envelopes; do not print them from the assembly.
2. Fit the two OTA ends; each includes its headstock once. Their local deck and
   end-fitting reliefs are model assembly provisions.
3. Fit the two blue side-furniture rails and the floor's 18 socket recesses.
   Keep the timber floor removable to preserve access to the existing fixings.
4. Fit the 18 separate stakes in their sockets. The 0.10 mm total clearance is a
   model trial value, not a tested bearing or sliding fit.
5. Fit four buffers using their 0.8 mm locating pegs in 1.0 mm pilots. This is a
   nominal 0.2 mm diametral allowance; the buffers are rigid display exteriors.
6. The two screw couplings glue to the central end pads. They are static detail
   and do not provide a working train-coupling interface.
7. Fit OTAHandbrakeObservedLeft at its assembly coordinates. Its small tab meets
   the outer solebar flange; the guide and hanging link are static connected detail.

Default socket walls are 0.30 mm in X and Y. Winch guide side strips, top bridge
and plate depth are 0.20 mm. These are specific inspected features, not a global
minimum-wall certificate. Named cores fill the inaccessible upper end-channel
interiors while preserving their visible faces and lower open toes.

VALIDATION OF THIS RELEASE

PASS —39 native final components, each one valid solid.
PASS —42 checks of actual drawing datums/feature positions.
PASS —new-body/final-part interference checks and changed deck/screw interfaces.
PASS —representative native height/thickness edits, restoration and reopen.
PASS —native assembled/exploded link geometry and saved view properties.
PASS —STEP reimport contains all 39 solids with matching volumes.
PASS —39 actual STLs: closed, connected, consistently oriented; no degenerate
       or duplicate triangles; dimensions and counts match their records.
PASS —actual geometry-only 3MF contents match the individual STL geometry.
NOT RUN —slicer import/layer preview, physical printing, fitting and running.
NOT RUN —independent maximum surface-error measurement and global wall analysis.

FreeCAD 1.0.0 was used. Display:0.01% deviation and 5 degrees. Export meshes:
0.01 mm absolute linear deflection,5 degrees angular deflection, Relative=False.
Fresh native triangulation was used. The 39 printed meshes contain 290,702
triangles in total. Requested mesher deflections are targets, not independently
measured error bounds or printer-accuracy claims.

The offscreen native GUI saved its colours, visibility and opening cameras;
those properties were checked in the saved files. OpenGL screen rendering was
unavailable in that environment. Visual review used exact exported geometry
rendered in Blender 4.3.2, not a claimed screenshot of the native GUI.

See verification_ota_t01.json, mesh_checks_ota_t01.json and 3mf_checks_ota_t01.json
for scope, tolerances, measurements and limitations. Source scripts are included.

REBUILD

Use a Python interpreter with FreeCAD, Part, Sketcher and MeshPart available:
  /usr/bin/python3 build_ota_t01.py
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 finish_freecad_views.py
  /usr/bin/python3 verify_ota_t01.py
  python3 check_stl_ota_t01.py
  python3 check_3mf_ota_t01.py

The first exporter dropped direct App::Link stakes from STEP. The delivered
exporter resolves each source Shape in a temporary exchange-only document;
those copies are never used as the native master. The complete saved FCStd
retains its real feature tree and shared linked stake definition.

PRIMARY SOURCES AND PROVENANCE

Original BR diagram OT001C, physical page 25:
http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf
Original diagrams courtesy of Chris Dugdale; original copyright BRB Residuary Ltd.

Adrian Nicholls,112380 at Taynuilt,30 August 1987:
https://www.flickr.com/photos/36034969@N08/6916231300
Andy Jupe/Gingespotting,112380 at Mossend,20 February 2012:
https://gingespotting.smugmug.com/Wagons/O-TOPS-Code/OTA/i-sczbTC8
Photographer's dated survey:
https://gingespotting.wordpress.com/2012/02/22/rusty-timber/
Supporting sister 112286:
https://gingespotting.smugmug.com/Wagons/O-TOPS-Code/OTA/i-J7vgjFJ

The reference_audit folder records exact source roles, conflicting datums,
photographic estimates, baseline preservation and limited verification results.
Full third-party photographs and the complete BR diagram book are not bundled.
The inherited OCA frame/suspension includes source-led geometry from the supplied
PJD1974 OCA model, whose supplied Cults README specifies private use. This pack
does not assert an open redistribution licence for those inherited shapes.

Build-time dependencies: FreeCAD Python modules; NumPy for mesh checks; Pillow for review boards; Blender for exact-CAD renders. Ordinary FCStd editing needs only FreeCAD.
