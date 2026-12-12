BR VGA - native OO fine-detail development, revision R02
==============================================

START HERE

Open CAD/VGA_Native_R02.FCStd in FreeCAD. The tested version is FreeCAD 1.0.0
with Open CASCADE 7.8.1. The file contains normal native features and expressions;
no construction macro, custom Python proxy or external mesh is needed to edit
it. Model units are millimetres and the scale is 1:76.2. Z=0 is railhead, X runs
along the wagon, Y across it, and positive X identifies end A.

This is an unnumbered production VGA to the principal BR VG001C dimensions,
with a late-1980s presentation choice. The source did not establish an individual
wagon number or date. It is not a VKA. The dimensional audit and illustrated
guide distinguish stated prototype dimensions, source-model measurements,
drawing-scaled/inferred detail and printing allowances. Roof rise, shoulder
position/radius, fixed-roof junction width and much small underframe detail
remain estimates. Digital qualification does not prove physical print, fit or
running performance.

The supplied originals remain in originals/; the accepted R01 master, meshes
and evidence remain in baseline/R01/. The revised project has
22 assembly components and seven fit coupons. Four sliding panels are separate,
editable closed panels. Their joints do not provide a working-door mechanism.
The four suspension modules represent rigid cosmetic suspension; no functional
compensation or springing is included.

R02 adds finer native geometry traced from the BR end elevation and calibrated
photographs of VGA 210550 and 210633. The photo scale uses the dimensioned
9000 mm wheelbase; the drawing uses independent horizontal and vertical scales.
The trace record distinguishes photographed, drawing-scaled, inferred and
printing-adjusted detail. It does not assign either photographed wagon's number
or later condition to this unnumbered production model.

The principal changes are paired rib fasteners, continuous curved centre seals,
fine runner edges and stops, broad end T-flanges, shallow channel crossbars,
separate metal-wire references, shorter leaf springs, sloping long links,
axlebox cover detail, sectioned crossmembers and a finer handbrake keeper.
The new rib/runner coupon uses the actual panel geometry. The accepted body
envelope, wheel/bearing, buffer, roof/body and coupling datums remain the basis.
The 0.30 mm fastener heads and 0.12 mm relief are deliberate FDM enlargements.

FILES

  CAD/VGA_Native_R02.FCStd        Native editable master
  CAD/VGA_R02_Assembly.step      Assembled printable solids, without wire/wheels
  exports/print/*.stl            Individual, oriented and placed on Z=0
  exports/assembly/*.stl         Same meshes at their assembly coordinates
  exports/step/*.step            Individual native solid interchange files
  exports/plates/*.3mf           Geometry-only millimetre plate arrangements
  parts_manifest.json           Exact filenames, rotations, triangle counts,
                                settings, hashes and interchange checks
  guide/                        Illustrated guide, dimensional audit, sources
  validation/                   Native, mesh, display and actual slicing evidence
  source/                       Reproduction, export and validation code
  originals/                    Preserved supplied files
  reference/                    Applicable reference extracts and image credits
  baseline/R01/                 Preserved accepted native model and evidence

Read guide/VGA_R02_Detail_Development_Guide.pdf for the new work. The R01
engineering guide in baseline/R01/ remains the dimensional/assembly background;
its validation describes R01 only. Current R02 results are in validation/.

The 3MFs contain geometry and arrangement only. They do not carry a qualified
Bambu printer/material/process profile. Assembly STLs are reference arrangements;
use exports/print for individual printing.

NORMAL EDITING

Select one of these tree objects and edit its Data properties:

  01 Dimensions (D): body envelope, wheelbase, floor, buffers and roof length.
  02 Manufacturing and interfaces (Fit): walls, seam, panel split, roof/shoulder
     profile, locating clearances, wheel/bearing and coupling interfaces.
  BodyDetails: end framing, rib fasteners, centre seals, runner detail, end caps,
     metal-wire representations, roof keys and panel assembly feet.
  UFrame: leaf/link/axlebox detail, sectioned crossmembers, handbrake keeper,
     module attachments, coupling and ballast provisions.
  03 Assembly display controls: exploded distance and coupling angles.

Press F5 to recompute, inspect the result, then save. Grey derived properties
have expressions; edit their driving controls instead. The read-only journal
spacing and aperture dimensions preserve prototype evidence. MinimumRadius
and CouplingSwing are inputs to the validation calculation/sweep; the actual
drawbar angles are AssemblyControls.CouplingAngleA and CouplingAngleB.

Use moderate changes and inspect mating parts together. The tested parameter
changes are documented in validation; they are not a promise that arbitrary
dimensions will form valid solids. Save a new working copy before experimenting.
No script is required to perform or retain an ordinary parameter edit.

ASSEMBLED AND EXPLODED VIEWS

The default view shows PrintedComponents, BoughtInReferences and MetalDetails.
The eight MetalDetails objects represent four operating rods and four formed
grabs made from 0.5 mm wire. They are not included in the printable meshes.
To inspect the exploded arrangement, hide those three groups and show
ExplodedParts (select
a group and press Space). The exploded links use the same native definitions,
including linked coupling parts. AssemblyControls.Explode=1 gives the normal
separation; 0 brings those links back to the assembled positions. Keep one
arrangement visible at a time. Keep FitCoupons, Construction and SourceReferences
hidden when viewing the complete wagon.

View Deviation is saved as 0.01 percent and Angular Deflection as 5 degrees on
the relevant native definitions. These display settings do not determine STL
resolution. The default export uses absolute 0.01 mm linear deflection and
5 degrees; buffers, suspension and the bearing/buffer bore coupon use 0.005 mm
and 2 degrees. Relative deviation is
disabled and the exporter explicitly converts degrees to radians. These are
requested meshing tolerances; no measured maximum surface deviation is claimed.

EXPORT AFTER EDITING

Keep the extracted project structure and work on a copy. Open the edited FCStd,
make it active, then execute source/Export_VGA_R02.FCMacro through FreeCAD's
Macro menu. The macro saves the active document, exports the assembled native
definitions, and refreshes STLs, STEP, geometry-only 3MFs and roundtrip checks in
this macro's project folder. It preserves the current display arrangement.

Do not use generic mesh subdivision to repair a surface. Edit the native shape,
recompute and export again. Previous slicing/validation reports only establish
the geometry and hashes recorded in those reports. Recheck changed geometry.

PRINTING AND ASSEMBLY

Start with a 0.2 mm nozzle and 0.08 mm layers on the Bambu Lab X1C. Each part's
PrintRotation and PrintNote properties, the manifest and the guide describe its
orientation. Plate arrangements allow for a 5 mm brim within the 256 mm bed.
Review supports in your own material profile, especially the thin panels,
roof/end keys, bearing seats, sockets and buffer heads. The delivered reports
include actual PrusaSlicer 2.9.2 diagnostics with a custom PLA/X1C-envelope
profile; they do not establish Bambu Studio machine-profile qualification.

The final diagnostic uses Arachne, a minimum bead width of 70% of the 0.2 mm
nozzle (0.140 mm), and a 0.005 mm slice closing radius. The smaller closing
radius preserves the narrow runner recess in the reviewed toolpaths. These are
documented diagnostic settings, not proof of physical feature survival; inspect
your Bambu Studio toolpaths after selecting the actual machine and filament.

Print the seven fit coupons and one suspension module first using the intended
material and profile. Inspect the leaf relief, link openings and support removal,
then check the rib/runner coupon after the intended primer and paint. Measure
the purchased bearings, wheelsets and coupling clips before committing to the
whole wagon. The nominal selection is Alan Gibson 4009 OO 12 mm plain-disc
wheelsets with 26 mm axles. Bearing outside dimensions, seating, wheel flange
envelopes and coupling retention remain physical fit tasks. See the parts list
in the guide for screws, wire, ballast, bearings and buffer options.

Assemble and test the underframe/wheelsets first, then the end/body alignment,
panels and roof. Keep the ballast secured and coupling pivots accessible. The
guide gives the complete order, clearances and specific limitations. The CAD
curve assessment uses radius 571.5 mm and +/-15 degree drawbar positions; it
does not prove coupled running or reverse-curve performance.

REPRODUCING THE NATIVE MODEL

Routine editing does not need a rebuild. To reproduce construction, extract a
second project copy, save/close any open VGA master and execute
source/Rebuild_VGA_R02.FCMacro in FreeCAD. It backs up an existing CAD master to
CAD/rebuild_backups/, then recreates the features from the source parameters,
applies the display settings and saves a fresh native master. Rebuilding uses
the values in source/native.py and the feature builders; it does not import your
edits from another FCStd. Re-export and revalidate after a rebuild.

The original VGA STL is an optional hidden alignment reference. If omitted,
construction still produces the native printable solids. Keeping it gives the
same reference group as the supplied document. Do not alter the originals.

See source/REPRODUCTION.txt for dependencies, command-line alternatives and
validation, and source/SLICE_VGA_README.txt for actual diagnostic slicing.
