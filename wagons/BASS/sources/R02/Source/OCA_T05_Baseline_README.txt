OCA WAGON T05 - BODY AND PHOTOGRAPHIC DETAIL
==========================================

Purpose
-------
This revision develops the visible OCA body on the accepted T04 running gear.
It prioritises prototype proportions and photographic appearance. It does not
require another bearing-fit trial before further modelling can continue.
All model dimensions are millimetres, OO at 1:76.2.

Contents and editing
--------------------
OCA_Wagon_T05.FCStd is the assembled native FreeCAD document.
OCA_Wagon_T05_Exploded.FCStd opens with the body separated above the frame.
Both files retain the parameter spreadsheet, constrained sketches, pads,
pockets, patterns, mirrors and native boolean history. No external geometry
proxy or source mesh is required to reopen or edit them.

Change yellow Parameters cells, then recompute. Green cells are derived.
The supplied Python modules rebuild the document in FreeCAD 1.0.0. Keep the
modules beside build_oca_t05.py. From the FreeCAD Python console, run:
  import runpy
  runpy.run_path('/your/folder/build_oca_t05.py')
The builder writes the regenerated files beside itself by default. Use a copy
of the folder to preserve this delivered checkpoint when experimenting.
The STEP assembly supports interchange but does not preserve feature history.
STL files contain individual components in initial fabrication orientations.
These orientations and minimum sections have not been verified in a slicer.

Body construction
-----------------
- Six separately modelled closed drop doors: three on each side.
- Four narrow, separate intermediate stanchions.
- Two framed ends integrated with the headstock function, without duplicating
  the visible bufferbeam. Existing buffer pilot centre datums are retained.
- One loose, removable timber-floor insert, with four stanchion cutouts.
- The door section distinguishes plain inner sheet, exterior channel ribs,
  broad top rail, lower rail, lower hinge details and upper securing details.

The separate doors represent a closed display assembly. Working hinge motion,
working catches and practical mounting clearances are not claimed as tested.
The floor is a loose insert and must remain removable for fastener access.

Drawing anchors, recovered and visually checked
-----------------------------------------------
Source: original BR schematic OC001A, Issue 1, Lot 4014, physical page 17 of the
Chris Dugdale Book320Part03 copy hosted by Barrowmore Model Railway Group.
The manufacturing GA referenced by the diagram has not been obtained.

Datum                         Prototype mm       OO mm
Overall width                     2570            33.727034
Between door inner faces          2435            31.955381
Between stanchion inner faces      2339            30.695538
Inside body length               10438           136.981627
Overall height above rail         2203            28.910761
Floor height above rail           1298            17.034121
End-door clear aperture           3595            47.178478
Centre-door clear aperture        2718            35.669291
Wheelbase                         6320            82.939633
Over headstocks                  10450           137.139108
Buffer centre height              1060            13.910761
Buffer centre spacing             1714            22.493438

The earlier 1288 mm floor height was a transcription error. The enlarged
original reads 1298. T05 corrects this by +0.131234 mm at OO.
The 2570 overall width is NOT the width between doors. Do not scale the supplied
thick-walled source uniformly to this number. Its wall/rib proportions cannot
satisfy all three drawing widths simultaneously.

Aperture dimensions describe clear loading openings, not the outer width of
each modelled door leaf. The residual 265 mm zone between aperture dimension
lines is 3.477690 mm at OO; it is NOT a measured solid stanchion width. The actual
model post is 1.5 mm wide, following the supplied reference, and stands within
that zone. Model leaf edges close towards the post with explicit fine seams.

Shape evidence and limits
-------------------------
The user-supplied PJD1974 OCA model provides measured rail, rib, channel,
stanchion and end shapes. It is a model reference, not an original engineering
drawing. Martyn Read's identified OCA photographs corroborate the external
features and comparatively plain interior. The Great Western Society's owner
page explicitly confirms wooden floors, steel drop sides and removable posts.
RAIB Bulletin 05/2009 describes six bottom-hinged doors and four removable
pillars; figure 4 resolves the upper securing pin and hanging retaining chain.
The incident door's bent top rail is not used as a nominal shape.

DoorWallThickness 0.5 mm and EndWallThickness 0.6 mm are model manufacturing
choices. Rail and rib projections are adapted to the diagram's overall width.
Small catch, hinge, chain and radius dimensions remain inferred or source-
model-led. They are editable, not represented as surveyed prototype sizes.
Floor thickness 0.6 mm, plank pitch 3 mm, groove width 0.2 mm and depth 0.12 mm are model
choices. Transverse plank direction follows the supplied reference; the
selected prototype photos do not prove its orientation or spacing. Change
FloorPlankAngle/FloorPlankPitch if better evidence becomes available.

Frame/floor integration
-----------------------
The finished timber surface stays at the corrected drawing floor height. The
structural deck is recessed by 0.6 mm; its underside remains FloorTop minus the
original 1.8 mm deck envelope. Its nominal material thickness is therefore1.2 mm.
The structural deck width follows the door skins, rather than the extreme rib
width. The broad inherited T04 solebars remain within the overall envelope;
their spacing remains a model engineering adaptation, not a measured section.

The two fixed-carrier screws change to M2 x 6 countersunk reference envelopes,
with matching native countersinks. The four sideframe screw heads also move
to the recessed structural surface. The timber insert conceals the access
holes and heads without raising the prototype floor.

The bearings, bearing holders, wheelbase, nominal wheels, fixed cassette and
rocking cassette retain their existing parameters. This revision does not
reopen bearing fits. Use the complete T05 assembly for its modified deck and
integrated ends; do not combine a T04 MainFrame/Headstock set with T05 body
parts. The T04 revision remains available separately.

Verification performed
----------------------
All 22 final manufactured parts are valid single solids. All 22 final STL
exports are closed, consistently oriented single surface components, with no
duplicate or degenerate triangles. Fresh meshes retain 0.012 mm linear chord
tolerance and use 0.20 rad angular deflection.

The six recessed-deck screw heads also clear the structural deck and finish
at its support surface. The assembly passes 25 drawing/actual geometry checks. 468 candidate pairs
involving the new body/floor were screened; 36 needed exact boolean checks,
and none had a positive-volume collision. Native edits to floor pitch and
door-wall thickness regenerated successfully in a separate copy, then restored
the original dimensions and volumes. Both native documents reopen correctly
with 43 links and the intended assembled/body-exploded visibility.

These are digital geometry and export checks, not physical test results.
See verification_t05.json, mesh_checks_t05.json and view_checks_t05.json.

Remaining modelling stages
--------------------------
The body is an unpainted geometry study, with display colours only. Full air-
brake equipment, disc/handbrake detail, buffers, couplings, hoses and final
wagon-specific labels remain future stages. Slicing, physical fit and running
have not been tested. The digital verification report records the checks
actually performed on this revision.

Sources and provenance
----------------------
[1] Original BR schematic OC001A, p17, Issue 1, Lot 4014.
http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf
Original copyright BRB Residuary Ltd; Chris Dugdale collection / Barrowmore.
Cropped dimensional excerpts are included only for this private design audit.

[2] User-supplied PJD1974 OCA model archive and its original readme.
The source readme specifies Cults private use. This work does not assert an
open-source or public redistribution licence for those source shapes. Retain
that provenance before any later public release.

[3] Martyn Read, OCA 112240, Starcross, 18 March 2007: side/end framing.
https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-8ZhT6HR/A
[4] Martyn Read, OCA 112060, Millbrook, 1 November 2006: empty-body interior.
https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-qgsfscG/A
[5] Martyn Read, OCA 112106, Teignmouth, 11 December 2005: side detail.
https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-Q4TTJq2/A
[6] Great Western Society / Didcot Railway Centre, OCA 112048 owner page.
https://didcotrailwaycentre.org.uk/article.php/686/contact.php?xForm=standard
[7] Rail Accident Investigation Branch, Bulletin 05/2009, figure 4 and paragraph 6.
https://assets.publishing.service.gov.uk/media/5a747a6b40f0b646cbc40217/090320_B052009_Maidenhead.pdf
[8] User-suggested Paul Bartlett OCA gallery, retained for further study.
https://paulbartlett.zenfolio.com/oca
Individual viewers were blocked during this work and were not used to claim
unseen details. No blocked access was bypassed.

Standalone photographer images are not included in the deliverable pack.
Follow the original links to examine the photographs and their context.
