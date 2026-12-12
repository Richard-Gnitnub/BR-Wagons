VGA R03 — Form Studio 1 resin design candidate
================================================
OO 1:76.2 • millimetres • FreeCAD 1.0.0 / OCCT 7.8.1

Start with guide/VGA_R03_Resin_Candidate_Guide.pdf, then open
CAD/VGA_Native_R03.FCStd in standard FreeCAD. Edit the D, Fit,
BodyDetails, UFrame or ResinCouponControls properties and press F5.
Every printable part regenerates from native features and expressions.
No builder or external mesh replacement is needed for normal editing.

R03 retains the independently audited VG001C geometry and R02 photo/drawing
traces. It refines supported heads, channel sections, seams and straps for
resin trials. The printer change is not new evidence about prototype dimensions.
The wagon remains an unnumbered production clasp-braked VGA, with the same
inferred roof cross-section and hidden-equipment limitations as R02.

Contents
--------
CAD/                         Editable native master
exports/print/               Individually oriented controlled-mesh STL files
exports/step/                Reconstructed native solids in STEP
exports/plates/              Geometry-only resin candidate 3MF layouts
exports/assembly/            STL geometry at assembled model datums
source/                      Builders, GUI macros and reproducible checks
guide/                       Illustrated supplement, audits and parts list
reference/                   Primary prototype/process sources and trace record
validation/                  Exact-file digital validation and native GUI views
previews/                    Flat-shaded renders of the delivered export meshes
originals/                   Supplied source files, preserved unchanged
baseline/R02/                Frozen accepted R02 CAD, source and evidence

22 assembly components plus 9 trial/fit coupons are printable. Wheelsets and
8 wire references are bought/made parts, excluded from printed geometry.
Assembled and exploded groups reference the same native component definitions.
Use AssemblyControls.Explode to adjust the exploded view. The aligned original
mesh remains in its normally hidden SourceReferences group.

Process target and scope
------------------------
Target: Formlabs Form Studio 1. Initial material trial: Alpha Model Resin V1,
50 micrometre layers; compare its supported 30 micrometre profile on coupons.
Formlabs lists a 200 × 125 × 235 mm build volume and 35 micrometre XY pixels.
Pixel pitch is not a minimum-feature or fit guarantee. Numeric fine details are
provisional manufacturing allowances until washed, cured and painted samples
have been examined. Broad walls remain 1.4 mm and the deck remains 1.8 mm.

The 3MF layouts contain geometry and candidate orientations only. Their
5 mm XY support-placement reserve, 2 mm bed-edge margin, 6 mm elevation and
2 mm top margin are geometric planning allowances, not generated support trees.
The Printing group's PrintRotation and PrintNote govern R03 orientations. For
the ballast ring, follow the25-degree tilt in PrintNote; the short inherited
Assembly phrase about its bottom face does not require flat-on-bed printing.
PreForm was unavailable. No FORM job, Formlabs slice, exposure profile or
support qualification is included. Independent mesh sections and a third-party
3MF import establish only the digital checks recorded in validation/.

Physical work still required
----------------------------
Print the comparison/fit coupons, measure the selected bearings and coupling
clips, check panel straightness and interfaces after cure, then trial a complete
wagon for fit, ballast retention, rolling and couplings. The 571.5 mm CAD curve
check does not prove running performance. See source/RESIN_REPRODUCTION.txt.

Display/export settings
-----------------------
Saved native display: 0.01% View Deviation and 5 degrees Angular Deflection.
Standard printed meshes: requested absolute linear deflection 0.01 mm / 5 degrees.
Buffers, suspension modules and the bore coupon use 0.005 mm / 2 degrees.
Relative=False and degree-to-radian conversion are explicit for every mesh.
The manifest records each part. These are requested meshing tolerances,
not a measured error bound.
R02 remains an independent FDM development baseline; its slicing evidence does
not qualify R03. Do not mix baseline exports with current ones.
