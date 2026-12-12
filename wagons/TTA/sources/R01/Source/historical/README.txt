BR 3D MODELS - TTA TT077A R01
CAIB 55503, Frodingham, 6 April 1991. OO 1:76.2. All CAD and export units are millimetres.
Issue date: 24 November 2026.

START HERE
1. Read guide/TTA_TT077A_R01_Guide.pdf for evidence, assembly, manufacturing choices and remaining checks.
2. Open CAD/TTA_TT077A_R01.FCStd in FreeCAD. The model was built and digitally checked with FreeCAD 1.0.0.
3. Use STL/ for individual print geometry. 3MF/ contains geometry layouts with quantities, not supported or sliced jobs.
4. STEP/ contains neutral solid exports. They do not preserve the native FreeCAD construction history.

CONTENTS AND COUNTS
17 component definitions: 16 assembly-part definitions and one fit coupon.
25 printed assembly pieces: 21 visible resin pieces and four FDM bearing carriers.
One extra FDM fit coupon. Two bought metal wheelsets appear as reference geometry and are not printable running wheels.

PRINT QUANTITIES
Underframe.stl: 1 x RESIN
TankBarrel.stl: 1 x RESIN
TankEndCap.stl: 2 x RESIN
TankCradle.stl: 1 x RESIN
PedestalSuspension.stl: 2 x RESIN
BearingCarrier.stl: 4 x FDM
AccessLadders.stl: 1 x RESIN
RoofWalkway.stl: 1 x RESIN
SingleActionManlid.stl: 1 x RESIN
MushroomVent.stl: 1 x RESIN
AuxiliaryRoofCover.stl: 1 x RESIN
HydraulicBuffer.stl: 4 x RESIN
BrakeLever_L.stl: 1 x RESIN
BrakeLever_R.stl: 1 x RESIN
AirAndDischargeGear.stl: 1 x RESIN
BrakeShoeSet.stl: 2 x RESIN
FitCoupon.stl: 1 x FDM (coupon; outside assembly)

EDITING
Open the Parameters spreadsheet. Edit its B-column cells as bare millimetre numbers (for example 1.1, not 1.1 mm).
Use ordinary FreeCAD recompute after an edit. The saved file uses native Part/Sketcher features and expressions; it needs no custom Python proxy.
The documented ranges are local study ranges, not a guarantee that arbitrary combinations will work or print.
The Scale cell records the OO job scale; it is not a tested global rescaling control.
The Assembled group holds A_ App::Links and Exploded holds E_ App::Links to the same component definitions.
Show one view group at a time; keep Construction and Components hidden during normal viewing.
ExplodeGap (B40) changes only the exploded spacing. Restore to 20 for the supplied presentation.

PROCESS STARTING POINT
Visible parts: Form Studio 1 / Alpha Model Resin V1 / 50 micrometre layers. Actual installed resin is unconfirmed.
Functional carriers: Bambu X1C / unfilled PLA / 0.4 mm nozzle / 0.12-0.16 mm layers, subject to measured trial fits.
End-cap locating clearance: 0.15 mm RADIAL, or 0.30 mm on diameter.
Carrier peg clearance: 0.20 mm RADIAL, or 0.40 mm on diameter. Cradle radial glue allowance: 0.18 mm.
TankWall: 1.00 mm. HeadWall: 1.15 mm nominal approximation, not a constant normal offset.
The barrel has open ends. Clean and cure internal surfaces before fitting the end caps.
Orient and support all resin parts in the actual slicer. Check cups, islands, fragile fittings and support access.

COUPON AND HARDWARE
Coupon peg holes, from left to right: 0.10 / 0.15 / 0.20 / 0.25 mm radial clearance against the 2.00 mm carrier peg.
Coupon bearing pocket diameters: 1.90 / 2.00 / 2.10 / 2.20 mm at default settings; pockets are blind, 2.00 mm deep.
Measure the actual brass bearings and wheelsets. The model assumes nominal 12.5 mm metal wheels and a 26 mm pinpoint axle.
An FDM coupon does not establish a fit in the resin frame: test the mating resin socket as well, after the intended wash and cure.
Couplings and ballast remain user-selected hardware; no working NEM coupling or sprung suspension is certified.

EVIDENCE AND LIMITS
The TT077A Issue 2 diagram fixes wheelbase, headstock length, buffer dimensions, wheel diameter and overall width.
Tank diameter, shell length, centre height, head shape and solebar width are documented inferences.
Only one prototype side/oblique photograph was visually accessible. Opposite-side, end and top photographic checks remain incomplete.
Six model views and detail renders aid inspection; they do not replace missing prototype photographs.
No production slicing, physical print, fit, handling or running test has been performed.
No full triangle self-intersection proof or measurement of actual maximum mesh-to-CAD error has been performed.
FreeCAD interactive OpenGL/opening-view inspection was unavailable; the native file was checked through recompute and saved-file reopening.
Use the final reports in evidence/ for exact digital checks and their scope.

TESSELLATION
Display: Deviation 0.01 percent; AngularDeflection 2 degrees.
Export: absolute linear deflection 0.005 mm; angular deflection 2 degrees; Relative=False.
Display deviation is a relative display setting. It is not the export chord tolerance.

PROTOTYPE SOURCES
BR TT077A Issue 2: http://www.barrowmoremrg.co.uk/BRBDocuments/Book300Part3Dugdale01_Issue.pdf (PDF page 397).
CAIB 55503 photograph: https://www.flickr.com/photos/60854097@N06/48697722573/ (Pats Trains UK / PWS collection).
Paul Bartlett catalogue: https://paulbartlett.zenfolio.com/standardtta (TT077A/B family and fitting identification).

PROVENANCE
Supplied reference: Maridunian_Models, TT/3mm 45T TTA Tank Wagon, Cults design 2124289.
The uploaded archive contained four STL files and no native CAD, drawing, instructions or licence file.
The supplied meshes informed comparison only. Their originals and copyrighted prototype images are not redistributed here.
Native construction and verification standard: BR 3D Modelling Reference Pack R01; railway OO profile.

REBUILDING
source/build_tta.py rebuilds this R01 model and overwrites the package CAD/STEP/STL exports. Work in a copy.
The build script records its FreeCAD module paths and off-screen invocation. Adapt installation paths to your computer.
source/make_3mf.py rebuilds geometry layouts. source/make_guide.py --final rebuilds this guide from final evidence and renders.
Ordinary model editing does not require running these build scripts.
