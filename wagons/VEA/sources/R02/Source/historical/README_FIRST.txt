VEA VANWIDE R02 - OO 1:76.2
24 November 2026

START HERE
Open CAD/VEA_Vanwide_R02.FCStd. The assembled view is the saved default.
Read guide/VEA_Vanwide_R02_Comparison.pdf for the reference comparison,
before/after views, assembly, editing and verification scope.
R01 is preserved as the accepted starting release. This pack is a new revision.

SUBJECT AND EVIDENCE
A closed-door, air-braked VE001B long-link Vanwide in its 1980s form, unnumbered.
BR diagram VE001B issue 3 supplies the principal dimensioned anchors: 70 mm over
headstocks, 86.273 mm over buffer faces, 40 mm wheelbase and 47.283 mm rail to crown.
John Dedman's 230079 (1987) and Steve Jones's 230038 (1983) supply the primary
condition references. Hugh Llewelyn's detailed preserved vacuum-braked Vanwide
photographs clarify shared body construction; their running gear is not copied.
Unlabelled outline traces and photo depths remain interpretations, recorded
separately from printed drawing dimensions in the evidence and comparison PDF.

WHAT CHANGED
Rounded, closed-bottom door pockets replace raised rectangular frames. Longer
bent grabs, offset rod-end cranks, shallow panel boundaries, lower fastener
relief, raised diagonal straps and spliced corner plates follow the photographs.
Pressed end ribs replace round beads. Their count remains 16 rows, with eight
lower, five full upper and three split round a broader open-bottom bonnet.
Additional arch/lap fixings, a deeper door-runner fascia and a second roof-edge
strip complete the body changes. The main roof arc and dimensions remain.
Visible gear gains brake blocks/hangers, open axleguards, shaped bearing
castings, spring eyes and a flat rising handbrake with a pierced guide.
Loose locking chains are left for fine metal chain/wire; resin latch and keeper
furniture is included. Couplings and air hoses are also bought/formed fittings.

DATUMS
Millimetres throughout. Origin: centre of the wagon in plan at rail-top height.
X runs along the wagon, Y across it and Z upwards. Headstock outer faces lie
at X = -35/+35 mm; axle centres at X = -20/+20 mm; floor datum at Z = 16 mm.
See evidence/completed_job_brief.json for the completed job brief.

PRINTED PIECES
One BodyShell; one Roof; one Underframe; one RG_Suspension_RH;
one RG_Suspension_LH; one RG_Air_Brake_Tray; four Hydraulic_Buffer.
Ten pieces from seven source definitions. Print four copies of the buffer STL
and one of every other STL. The reference wheels are not printable exports.

BUY / FORM
Suitable nominal 12.5 mm OO metal wheelsets, measured brass bearings, fine screw
couplings and formed 0.35 mm wire air hoses. Optional fine locking chains.
R02's 1.2 mm-wide brake blocks have 0.35 mm radial tread clearance and nominal 0.15 mm
axial flange clearance against the supplied reference wheels. Recheck the
selected metal wheels: actual dimensions, axle fit and running remain untested.

MANUFACTURING BASIS
Formlabs Form Studio 1; Alpha Model Resin at 50 micrometre layers is a starting
assumption. Use the current available profile for the actual resin. No PreForm
support/island check, physical print, cure, handling or running trial is claimed.
Body wall 0.9 mm; roof skin 0.8 mm; floor 1.5 mm. Joint clearance 0.15 mm per side.
The formed door pockets leave 0.62 mm at the measured pocket floor section;
this is not a certified global minimum wall analysis. Grabs are 0.32 mm diameter,
operating rods 0.40 mm and guide holes 0.40 mm; survival remains a physical trial.
The detailed underframe now has fine 0.40 mm handbrake plates: treat its complete
export as a resin part. The separate roof and open body keep supports accessible.

ASSEMBLY
Clean/cure to the resin instructions. Trial-fit the bearing cups and wheelsets
in the handed cassettes; check free rotation, flange clearance and axle length.
Fit cassettes and air-brake tray to the underframe. Check that the van sits
square. Add body, buffers, bought couplings and formed hoses; fit the roof after
painting and internal access. Do not force the nominal locating joints.

EDITING
Normal edits need no builder or custom Python proxies. Use Parameters and
ordinary recompute; show Assembled_View or Exploded_View, one at a time.
Source features live in Native_Construction; authoritative finished parts in
Physical_Components. Both arrangements link those same sources.
The model is not an unrestricted wagon-variant generator. Prototype anchor
values and some small-detail positions are deliberately tied to this condition.
The comparison PDF and parameter_inventory.csv distinguish controls and their
purpose. Tested changes/restorations are in evidence/final_validation.json.

FILES AND VERIFICATION
CAD: editable FreeCAD master. STL: millimetre component meshes. STEP: geometry
exchange (definitions and complete assembly). Previews: actual CAD-derived
geometry, including matched detail views. Source: actual build/validation/
render/report scripts. Evidence: measured checks, references and trace records.
Mesh target: 0.005 mm absolute linear, 2 degrees angular, Relative=False. This does
not establish a measured maximum surface error or printer accuracy.
For STEP re-exports, use source/export_step.py as documented in REPRODUCE.txt.
Its curve-preserving exchange copies avoid the diagnosed crank-face and
reservoir-cap transfer faults; the native model and physical boundary stay unchanged.
Testing uses FreeCAD 1.0.0 / OCCT 7.8.1. Live FreeCAD OpenGL inspection was not
available; persisted GUI properties and actual geometry CPU renders are checked
separately. Other FreeCAD versions have not been independently qualified.

COPYRIGHT / REFERENCES
Full rights-reserved VEA photographs are linked, not reproduced. The included
Hugh Llewelyn photo crops/annotated figure adaptations remain CC BY-SA 2.0;
see guide/assets/asset_credits.json and the comparison PDF for attribution,
source URLs and licence. This identifies image licensing, not CAD authorship.
