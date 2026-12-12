BR VBB VAN - R02
OO / 1:76.2 / millimetres
24 November 2026

OPEN THIS FIRST

R02 STATUS: DIGITAL REVISION COMPLETE.
Source review, native core, targeted edits, roof variants, STEP and mesh/export
checks pass. Both sides, both ends and the underside have been inspected;
the defining-feature inventory records inferred and unresolved details.
R01 files and accepted evidence remain separately preserved. The six unchanged
FDM inputs retain their actual R01 diagnostic slice evidence by exact file hashes;
other R02 results are recorded against the revised native and export files.
Physical and production-slicing trials remain open as described below.

VBB_R02.FCStd is the editable master. It contains the native feature history,
named dimensional controls, one authoritative definition for every component,
and linked assembled and exploded arrangements. Ordinary edits and recompute
do not depend on a Python proxy, an external builder, an imported mesh or an
online photograph. The construction scripts are supplied for reproduction.

The illustrated guide is in documentation/. The assembled and same-scale
R01/R02 detail comparison is previews/revision_preview.png. Printable STL files are separated
into exports/resin/ and exports/fdm/. The STEP assembly and three geometry-only
3MF review layouts are in exports/. The 3MF files contain no supports, exposure
settings, material settings or machine instructions.

Current R02 review layouts:
  VBB_R02_resin_plate_01.3mf: 19 objects, including the resin detail coupon.
  VBB_R02_resin_plate_02.3mf: the two tread-brake assemblies.
  VBB_R02_fdm_plate_01.3mf: six objects, including the bearing-fit coupon.
These counts include trial pieces; the wagon itself remains 25 printed parts.

SUBJECT AND COMPLETED BRIEF

This is an unnumbered, representative production VBB from Ashford lot 3726 in
its through-vacuum-pipe condition. It is not a reconstruction of one named van
on one photographed date. The prototype has two large sliding leaves on
each side and plain, non-ventilated ends. The model's doors stay closed.

The construction and verification method is BR 3D Modelling Reference Pack R01.
Its OO profile is retained, with the current request for fine resin visible
parts and suitable FDM functional parts taking precedence over its FDM defaults.

Primary geometry: BR VB003K issue 1, Book320part4Issue.pdf, page 39. This later
VBA drawing identifies production lot 3726 and specifies air block brakes,
hand levers, FAT4 UIC suspension, hydraulic buffers and BR screw couplings.
The earlier BR 1/257 drawing, BRFreight1Issue.pdf page 220, supplies additional
body/door evidence. Its experimental lot 3696 disc brakes are NOT carried over.
The later VBA drawing establishes the production brake family; exact carry-over
of every later brake fitting to original VBB condition remains qualified.

Photographs of former VBBs 200260, 200280 and 200292, later coded VBA, establish
the door ribs, handle arrangements, plain ends, roof hem and local suspension
appearance. The supplied Paul Bartlett gallery could be read as text but its
photographs were blocked; direct Bartlett visual comparison is NOT RUN.

Principal OO datums use the production metric drawing divided by 76.2:
  Length over headstocks        134.002625 mm
  Length over buffer faces      147.650919 mm
  Wheelbase                      83.005249 mm
  Maximum roof width             35.328084 mm
  Roof crown above rail          49.160105 mm
  Floor top above rail           15.669291 mm
  Buffer centres above rail      13.832021 mm
  Buffer lateral centre spacing  22.493438 mm
  Nominal bought wheel diameter  12.500000 mm

These digits preserve the conversion calculation; they do not imply prototype
accuracy to six decimal places. The selected bought wheel is nominal 12.5 mm,
compared with 12.493 mm from the rounded production drawing.

Inside length 128.163 mm and width 33.084 mm describe the prototype load space;
each 63.084 mm doorway is a clear opening. None is an outside body or closed
leaf measurement. The closed model has a functional shell interior and inward
print walls, so its cavity is not a scale reconstruction of the load space.
The residual between inside length and two clear openings does not establish
the centre seal; the photograph-supported 0.50 mm meeting strip remains.
BodyWidth 34.2 mm is the inferred plain wall outer width; fittings extend
beyond it. DoorSpan uses the inside-length datum as a
qualified modelling reference supported by photographic comparison.

Axes: X is longitudinal, Y transverse and Z up from rail level. X0 is the centre
of the wagon. Assembly STEP geometry retains these datums. Individual print
STLs use an agreed part orientation and an exact minimum Z of zero. Do not
print the files in evidence/render_meshes/: these are assembly-position render
copies and bought-part references.

WHAT CHANGED SINCE R01

The fresh review found visible omissions and local placement errors missed by
R01's broad feature inventory. Main published datums and the FDM interfaces
remain unchanged. R01 native files, exports and evidence are preserved.

Roof: the production VB003K linework and an independently rectified end photo
support a flatter profile. RoofRise changes from 5.90 to 5.40 mm; RoofHemDrop
changes from 1.44 to 1.94 mm. Crown and overall width stay fixed. The photo's
raw crown closes within 0.21 mm of the published height. A working +/-0.3 mm
source uncertainty covers this approximate section; the drawing is not a
survey of a perfectly circular roof. A concealed eaves relief addresses the
roof/endpost fit while preserving the visible profile.

The verification pass also corrected an axlebox-dome expression whose squared
units reparsed differently after reopening. Explicit multiplication preserves
its intended size through ordinary native recompute. This is an implementation
repair, not a change to the selected photographed dome geometry.

Side fixings: replace 20 isolated heads per side with seven fixing columns on
each leaf, at 10/20/35/50/65/80/90% of leaf width. Each column has 24 nominal
sites, 1.05 mm apart, beginning 1.35 mm above the sill. Dense horizontal rows
occur only at top, middle and bottom, at 1.0 mm pitch. Sites obscured by paint
are regularised. Substrate and field cuts complete before the final fixing
union; complete heads whose centres lie within a 0.20 mm guard of nominal
wells are omitted to prevent fragile slivers. The 24 vertical and 63
horizontal sites are nominal counts before suppression. The selected site
topology stays fixed for this vehicle; surviving positions and diameters
remain live native expressions. This guard is a deliberate print adjustment.
Extra thin fixing lines are not new structural ribs. Head diameter 0.22 mm and
relief 0.10 mm are printable detail allowances, not measured prototype head
sizes.

The native profiles retain 1,360 side-head circles after suppression; that
is a model count, not a surveyed prototype fastener total.

Latches: distinguish shaft axes from well centres. The three shafts sit at
20/50/80% of the left leaf, 0.45 mm inside the right edge of their wells. For
3.8 mm wide wells, centres lie 1.45 mm left of the shaft. Keep the 3.8 x 6.2 mm
well envelope and 6.8 mm floor-relative bottom. Add long shanks, local collars,
pivots and fuller cranked handles, with rotational handedness preserved.

Ends: add four paired fastener groups on each removable roof fascia, at
transverse centres +/-14.9 and +/-5.95 mm; pair spacing is regularised to
0.85 mm. Corner strips use six close pairs alternating with five singles.
Lower the high door stops to 14.0-15.6 mm above floor. Move the low lamp-iron
backplate to 6.1 mm off centre, opposite the high stop, and 0.8-2.5 mm above
floor. Projecting tongues and unseen reverse-end details remain simplified.

Running gear: use the longer handbrake seen on 200260, with local pivot +16,
guide +52 and grip +58 mm; pivot-to-grip extent 42 mm. The other side is a
rotational inference with independent controls. 200280 and 200292 show an
inboard guide, so this selected arrangement is not universal. Reduce buffer
barrel/collar diameters to 2.5/2.7 mm while retaining the published head size.
Add the axlebox dome, photographed headstock fixing groups, a lower V-shaped
bracket on each headstock, and two schematic bought screw-coupling references.
The V bracket's original VBB carry-over/function is uncertain; it is not a
certified step or load-bearing component. Cosmetic fixing and guide-hole
counts include inferred repeats and should not be described as a full survey.

WHAT IS PROVIDED

25 assembly parts: 20 resin and 5 FDM.
  Resin: body shell, separate roof, two solebars, four suspension/axlebox units,
  two headstocks, four hydraulic buffers, two brake assemblies, two hand levers,
  air reservoir and brake cylinder.
  FDM: structural floor and four removable bearing blocks.

Two additional trial coupons:
  Bearing fit: 2.05 / 2.15 / 2.25 mm pockets, 2.8 mm deep, with 3.2 x 0.4 mm
  flange seats. The notched end identifies the smallest bore.
  Resin detail: relief heights 0.10 / 0.15 / 0.20 / 0.25 mm and thin walls
  0.20 / 0.25 / 0.35 / 0.50 mm. One to four dots identify the columns.

The nominal metal wheelsets and axles are schematic bought-part envelopes.
Four native metal references make the proposed through-vacuum and air routes
and two screw couplings reviewable. Pipes are intended as formed metal wire or
flexible hose; couplings are bought fittings. None of these four references
is a resin print part or a functional coupling design. The manifest records
wire lengths/bends and mounting limits. The headstocks retain coupling slots.

FINE DETAIL AND DECLARED INFERENCES

Rechecked and retained: seven intermediate horizontal ribs / eight panel
courses; three operating wells in the left leaf and one narrow outer grab in
the right; plain ends without glazing, vents, corrugations or ladders. The
narrow centre meeting strip remains. Unverified roof bow-end strips stay
omitted; the separately visible roof-fascia head pairs are now present.

The body audit uses the actual public 1280-pixel photographs. Enlarging them
does not create more source resolution. Paint, corrosion, perspective and
projecting fittings obscure exact sites. Vertical side pitch is approximately
1.05 +/-0.1 mm; phase about +/-0.4 mm. Latch positions carry about +/-1 mm
source uncertainty. Lamp/stop positions carry about +/-0.4 mm. Roof-fascia
pairs show 0.68-0.97 mm spacing before regularisation. Pixel calculations do
not establish prototype manufacturing tolerances.

Both sides and ends of one original-period vehicle are unavailable. The
reverse-side mechanisms, opposite corner repeats and reverse-end details are
inferred from the family arrangement. No small photographic left/right
variation is treated as proven asymmetry. The observed handbrake variation
between later vehicles is retained explicitly in the chassis audit.

Plain wall outer width 34.2 mm, local sections, exact spring leaf count, hidden fixings and
fine bracket shapes remain inferred. Original VBB vacuum-hose handedness,
clamps and underfloor routing remain unresolved. Springs, doors and brake
gear are rigid cosmetic geometry, not working mechanisms. Later VBA brake
and lower-bracket details do not prove every original VBB-period fitting.

The full body, dimension and chassis audits retain coordinates, the source
transform definitions, recommendations and no-change findings. Analytical
figures are our own work. Original third-party photographs and complete
books are not redistributed; source links are in the guide and references.

MANUFACTURING STARTING POINT

Visible parts: Formlabs Form Studio 1, Alpha Model Resin V1 at 50 micrometres
as a proposed trial profile. The published build volume is 200 x 125 x 235 mm.
The installed resin has not been measured or confirmed. PreForm support/island
inspection, exposure settings, printing, washing, curing and physical fitting
have NOT RUN. Do not treat a 3MF review layout as a production resin job.

Body walls are 0.9 mm inward; the roof has a 0.8 mm radial shell. Handle wells
remove 0.42 mm, leaving a nominal 0.48 mm back wall in the plain side plate.
The eaves hem is 0.25 mm. Relief and spring leaves are intentionally fine and
require a resin trial. No blanket shrinkage compensation has been applied.
JointClearance is PER SIDE, initially 0.15 mm.

Functional parts: proposed Bambu Lab X1C trial with a 0.4 mm nozzle and 0.12
mm PLA layers. The pack's familiar fine-detail FDM default is 0.2 mm / 0.08
mm; this functional-parts trial deliberately uses the coarser profile. The
current installed nozzle and material have not been verified. The floor
exports top face down for a broad bed contact; bearing blocks export with
bearing mouths upwards. The bearing coupon already has vertical bores. The
diagnostic PrusaSlicer results, exact input hashes and layer plots are in
evidence/fdm_diagnostic/. They are not a Bambu machine job.

Metal parts and fixings to obtain/measure:
  Two nominal 12.5 mm wheelsets on 26 x 2 mm pinpoint axles.
  Four flanged brass cup bearings: all pocket values are adjustable trials.
  Four M1.6 bearing-block screws, reached from above with the roof removed.
  Four M1.6 nuts and four screws for the removable floor. Nut across-flats
  starts at 3.2 mm, with a 0.15 mm allowance on each side of the hexagonal pocket.
  The open nut pocket is 1.45 mm deep. Choose screw length after measuring the
  bought head, nut and cured parts; no unmeasured screw length is certified.
  Two fine screw couplings fitting the 1.2 x 2.2 mm headstock mounting slots.
  Wire/tube to suit the displayed pipe route: nominal vacuum 0.8 mm, air 0.55 mm.

The OCA underframe was inspected but its frame, floor datum and visible
suspension were not geometrically compatible. This model uses new VBB geometry.
The adjustable bought-bearing convention and serviceable holder method carry
across as trial interfaces. The accepted OCA files remain unchanged.

ASSEMBLY AND ACCESS

1. Print the relevant coupons, measure the bought bearings and hardware, and
   adjust Parameters before printing all components. Re-export after edits.
2. Fit the four M1.6 floor nuts from above into the body shell's open hexagonal
   pockets. Keep these pockets and the fixing bores clear of paint and resin.
3. Fit the purchased bearings and wheelsets to the four FDM bearing blocks.
   Fix the blocks through the floor from above. Establish free rotation and
   endplay with the actual axle/bearing combination; no physical fit is claimed.
4. Fit the cosmetic solebars, suspension, headstocks and brake equipment against
   their matching floor faces. Test the wheel clearances before bonding.
5. Fit buffers and bought screw couplings. Thread and form the pipework through
   its seats, using the native references as an inferred fitting template.
6. Seat the body on the floor and insert the four floor-retaining screws from
   below. Their axes are X +/-54 mm, Y +/-12.6 mm. The counterbores lie inboard
   of the solebar flanges. Test screw length and avoid loading the thin shell.
7. Fit the roof's concealed end locating ribs. Leave the roof removable for
   access to the bearing screws and captive floor nuts. Do not seal it in place
   before physical fitting and running trials.

EDITING THE SAVED MODEL

Open Parameters and edit the yellow value cells, then recompute. Source status,
purpose and practical ranges appear beside each control. Do not edit a source
and a derived value to conflicting numbers. The source definitions and linked
arrangements are distinct tree groups; hidden construction is intentional.

To inspect the exploded arrangement, hide Assembled and show Exploded. Change
the dimensionless Explode value to adjust presentation spacing. These offsets
do not alter part geometry or printing fits. Restore 1 for the supplied layout.

The saved R02 master passed 22 independent core checks: stable enforced reopen/
recompute, valid components, fully constrained native outlines, shared links,
published datums and interference checks. Fresh forward trials passed for
RivetDiameter 0.22 -> 0.26 mm and RecessWidth 3.8 -> 4.0 mm. All 1,360 tested
circle radii and all six actual well openings responded; linked views followed.
The earlier HandbrakeLengthL 42 -> 44 mm trial remains applicable after exact
BRep and link identity checks on the final parts. JointClearance 0.15 -> 0.20
mm produces an exact 0.200 mm minimum roof gap. RoofRise 5.4 -> 5.5 mm changes
the real arc and end profile while preserving crown, width and a 0.150 mm
minimum gap. Both roof trials remain valid with no overlap and use reopen
resets. The final exports were regenerated from the saved master and checked.
These are bounded trials, not a range sweep or proof of every possible control
combination.

Allow a detailed body recompute to finish before making another edit. The
RivetDiameter and RecessWidth forward trials took 71.08 and 76.38 seconds in
this runtime; speed depends on hardware and the edited feature history.
The successful reset check reopens the untouched baseline file; it does not
claim a reverse recompute in the edited session.

After a meaningful edit, inspect the body, ends, underside, joints and wheel
clearances. Save the FCStd, then regenerate exports from that saved document.
The supplied STL/STEP/3MF files do not update automatically when the CAD changes.

TESSELLATION AND VERIFICATION

Saved display: View Deviation 0.01 PERCENT, Angular Deflection 5 degrees.
Print mesh export: absolute linear deflection 0.005 mm, angular deflection
2 degrees, Relative=False. The angular input to MeshPart is explicitly radians.
These are meshing targets, not printer accuracy claims or a globally measured
maximum surface-error guarantee.

The native core, targeted edit and roof variant reports pass. The checked STEP
contains 25 valid solids; its volume differs from the validated native assembly
by 0.010387 mm3, within the unchanged 0.022536 mm3 tolerance. All 27 STL files
pass independent topology, bounds and volume checks against native geometry.
All three geometry-only 3MF layouts pass the stock native importer, with the
expected 6 / 19 / 2 solid components, no non-manifold edges and facet totals
matching the layouts. Indexed layout checks also pass. The hash-bound records
identify the exact delivered files and the scope of each check.

All six FDM STL files are byte-identical to the actual preserved R01 sliced
inputs. The limited PrusaSlicer 2.9.2 diagnostic is therefore retained with an
explicit reuse record, not described as a new R02 slice. It remains a generic
0.4 mm / 0.12 mm PLA diagnostic, not a Bambu machine qualification. No unrelated
R01 pass is presented as an R02 result.

Saved GUI properties and mesh previews do not establish a successful interactive
FreeCAD OpenGL inspection. Final R02 renders were reviewed against the source
inventory, including both sides and ends, underside and an oblique latch close-up.
The inventory binds the inspected views to their exact file hashes.

Physical print quality, cured fit, strength, wheelset performance and running
through curves/turnouts remain NOT RUN. Exact original VBB pipe arrangement and
all omitted/unresolved prototype details remain qualified in the source audit.

REPRODUCING THE DELIVERABLE

The source/ directory contains the actual builder, native helpers, independent
validator, export/readback checks, rendering and diagnostic slicing scripts.
The native master has no dependency on those scripts for ordinary recompute.

Build/export entry points in the supplied Linux runtime:
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vbb.py
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_saved.py
  python3 source/prepare_mesh_layouts.py
  python3 source/render_vbb.py

FreeCAD Python modules were at /usr/lib/freecad-python3/lib. For another FreeCAD
installation, use its Python environment or adjust that build-time path.
Mesh layout/readback and rendering require NumPy and Pillow; the renderer uses
the installed DejaVu Sans fonts at the standard Linux font path. The FDM slice
checker additionally requires Matplotlib and a working PrusaSlicer executable
(2.9.2 was tested), passed with --slicer. Its --gcode-dir argument should point
to a separate scratch directory: those generic diagnostic toolpaths are not a
Bambu machine job and are not part of the deliverable. The guide's HTML is
editable; its authoring script requires WeasyPrint and PyMuPDF for PDF output.
Matching guide typography also requires Nimbus Sans (URW Base35) system fonts.
The photographic trace script also needs the original photograph at the source
URL and its documented local filename. It is not needed to open or rebuild CAD.

The independently generated PNGs are geometry studies, not slicer screenshots.
Only explicitly labelled FDM layer plots document slicing. No physical print
or successful running trial is implied by a CAD or mesh PASS.
