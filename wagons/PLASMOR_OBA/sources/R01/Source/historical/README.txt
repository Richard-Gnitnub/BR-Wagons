BR PLASMOR OBA R01 — READ FIRST
OO scale 1:76.2 • release date 27 November 2026

DELIVERABLE AND ACCEPTANCE
The native FreeCAD model represents OBA 110535 as photographed by Tom Young at
Cricklewood Depot on 15 April 1989 during the Railfreight 89 exhibition. This is
the strongest dated individual found for the requested early wooden-door form.
It does not establish the wagon's 1988 appearance, ordinary revenue-service load,
or the contents of an unseen side or interior. Read the illustrated construction
and verification guide before manufacture.

BR_Plasmor_OBA_R01.FCStd is the editable master. Geometry uses stock FreeCAD
features, constrained sketches, expressions, spreadsheets and same-document
links. Normal editing requires ordinary recompute, not a builder or custom proxy.
The source permits an independent clean reconstruction; exports are derived
manufacturing/exchange files and do not replace the editable master.

Digital verification, historical evidence and physical acceptance are separate.
Selected geometry, joint, service-path, recompute, export and regeneration checks
have been executed. Exact results and retained diagnostic failures are in records/.
Printing, supports/slicing, cleaning/curing trials, assembly fit, hardware fit,
durability, transfers, painting and running have NOT RUN. There is no physically
qualified resin profile or ready-to-print slicer job in this release.

OPEN AND EDIT
1. Copy the package to a writable directory and open BR_Plasmor_OBA_R01.FCStd
   in FreeCAD. Tested numerical/native runtime: FreeCAD 1.0.0, OCCT 7.8.1.
   The saved file contains colours, visibility and an orthographic camera.
2. Begin with group 00 Read first. Open Parameters to edit driving dimensions.
   Yellow value cells are editable; derived expressions should be kept unless
   their relationships are intentionally changed. Values use model millimetres.
   Metadata stores scale/identity/reference information separately.
3. Recompute (F5), inspect changed geometry, then save a new revision. Use the
   parameter inventory to check which features a control drives. Fixed topology
   includes four doors each side, six provisional stowed bolsters and four upper
   channels per end. Changing topology requires editing native features.
4. Show one presentation at a time: Assembled, Exploded, RaisedStanchions,
   StaticLoading, ExhibitionLoad or RepresentativeLowLoad. They link the same
   definitions. Optional parts and coupons are not additional fitted wagon parts.
5. Preserve the supplied release. The modelling source can also rebuild to a
   fresh directory as described in REPRODUCTION_AND_VERIFICATION.txt.

The runtime could save and verify native presentation properties but could not
create an OpenGL context. Interactive FreeCAD viewport inspection remains NOT RUN.
The delivered PNGs show the actual exported CAD triangles using the supplied CPU
renderer; they are not generated concept illustrations. Some native face colours
cross a paint boundary approximately. SVG artwork and its guide govern placement.

PACKAGE MAP
  BR_Plasmor_OBA_R01.FCStd       Native editable master
  BR_Plasmor_OBA_R01_Construction_and_Verification.pdf
                               Illustrated research, construction and test guide
  source/                      Complete builder, renderer and independent checks
  exports/step/                85 manufacturing parts and three assemblies
  exports/stl/                 85 manufacturing STLs, organised by process
  exports/3mf/                 Nine geometry-only layouts: eight resin, one FDM
  exports/assembled_mesh/      112 assembled component meshes for review/rendering
  views/                       Actual CAD views, orthographics and end trace
  artwork/                     Scalable decals, placement and brass-wire templates
  research/                    Prototype sources, selection, trace and uncertainties
  reports/                     Component, parameter, interface, hardware and part lists
  records/                     Machine-readable build and verification evidence
  records/development_history/ Retained superseded tests and failed diagnostics
  baseline/                    Identified donor source/native and tested snapshots
  standard/                    BR 3D Modelling Reference Pack R01 source standards
  SHA256SUMS.txt                SHA-256 file manifest for the package contents

COMPONENTS AND PROVENANCE
112 manifest definitions comprise 65 empty-wagon printable parts, 27 bought/wire
references, 14 fit/detail coupons and six optional printable parts. The optional
parts are the alternative lowered door, two high and two lower load banks, and a
display trestle. Across all categories, 90 components retain donor geometry,
three are modified and 19 are new. Of the 65 empty-wagon printables, 60 are
unchanged, End_A/End_B/Interior_Deck are modified, and two extensions are new.

BR OBA R01's native master and accepted source were only read/copied. Its identity
and preservation evidence are recorded. Reuse of its manufacture and family
interfaces does not prove that all details of donor 110678 match 110535. Inherited
fine suspension sections, hidden brake routes, donor door-fitting offsets,
opposite-side markings and unmeasured bought hardware remain qualified.

PRINCIPAL DIMENSIONS AND DATUMS
X is longitudinal, Y transverse and Z above rail. Origin is the wagon centre at
rail-top level. End A is negative X; side L is negative Y and is assigned to the
photographed side. Dimensions below use the inspected metric BR sheets, not
rounded imperial conversions:
  Headstock faces:          10450 / 76.2 = 137.1391 mm
  Wheelbase:                6320 / 76.2 =  82.9396 mm
  Overall buffer faces:    11490 / 76.2 = 150.7874 mm
  Floor above rail:         1288 / 76.2 =  16.9029 mm
  Original end top:         2616 / 76.2 =  34.3307 mm
  Maximum published width:  2674 / 76.2 =  35.0919 mm, including fittings
  Conversion end rise:                     5.4000 mm, photograph inference
  Conversion upper width:                 28.0000 mm, photograph inference
  Conversion end top:                     39.7307 mm, derived

The extension trace has approximately +/-1 to 1.5 mm model-scale uncertainty.
Flat end face width is an inferred datum, not the published maximum width.
Original rounded end shoulders remain below a narrower flat-topped extension
with four channels. Inner faces, sections and attachment detail are interpretations.
The inspected OB001E sheet does not dimension the tall extension. The referenced
works GA and actual Rolling Stock Recognition 2 drawing were not inspected.

MANUFACTURING AND SERVICE
The recovered intended visible-part process is Formlabs Form Studio 1 with Alpha
Model Resin V1, a 50 micrometre trial and an optional 30 micrometre coupon comparison.
No global shrinkage correction is applied. Concealed structural/functional parts
use the Bambu Lab X1C route. Profile values and fits are provisional until trials.

Resin layout envelopes reserve 10 mm per side for supports, 10 mm at bed edges,
20 mm total between parts, and 6 mm support lift inside a 200 x 125 x 235 mm volume.
FDM layouts reserve 3 mm per side for brims, 6 mm total between parts and 10 mm at
bed edges inside 256 x 256 x 256 mm. These are envelope reservations, not generated
supports. The 3MF files contain geometry, names and placements only. Open them as
geometry layouts, not prepared slicer jobs. STL coordinates are millimetres by
agreement; STL itself has no units field.

Print the relevant coupons first. The actual bearing, axle points, wheel flanges,
coupling head and hardware must be measured. The catalogue 12 mm wheel choice is
an intentional allowance against the BR 952 mm prototype wheel (12.4934 mm OO).
Keep coupling height independent of wheel diameter.

Clearances are labelled per side, radial, diametral or total. The new end peg/socket
fit uses 0.15 mm RADIAL clearance; 0.30 mm TOTAL axial relief and a 0.10 mm TOTAL
panel gap. Load pins have 0.15 mm RADIAL clearance and 0.10 mm TOTAL bottom relief.
Floor loop wire bores have 0.10 mm DIAMETRAL relief. Do not interpret all these as
an extra amount to apply to each mating dimension.

Service order: remove loads; remove the six inner stanchions and their hoops;
lift the deck with its six provisional bolsters and eight floor loops. The original
ends and upper extensions can remain fitted. Extensions also withdraw separately.
Wheelset/bearing-carrier modules and coupling cassettes withdraw downward after
retainers are released. Tested paths sample the complete stated travel, not only
the seated fit. Continuous swept-volume certification and physical servicing are
NOT RUN. The rejected deck-first path is preserved as a diagnostic FAIL.

Hollow load shells are open below for cleaning and supported on four deck feet per
bank; they do not rely on doors. Local measured scored sides are 0.705 mm and
0.725 mm, and roof seams 0.700 mm. The 0.020 mm side asymmetry is a declared
retained digital design deviation. The original nominal/symmetry probe FAIL is
preserved; this does not establish a global minimum wall or physical strength.

LOAD, LIVERY AND DISPLAY LIMITS
The high option follows the two raised groups visible on the selected exhibition
photograph. Exact blocks, pack dimensions, hidden layers, spacers, wrapping and
straps are provisional. The lower option is a representative block-load study,
not a documented dated consignment. The empty wagon remains independently usable.

The six stowed donor turnover bolsters remain a replaceable continuity assumption.
OB001E documents securing loops for Spanset straps, but eight loops at the chosen
stations are a provisional interpretation. Their bores and load sockets are separate
from the doors. No later PNA mesh arrangement has been substituted.

StaticLoading is a supported non-working door/stanchion geometry study. It is not
a photographed unloading scene of 110535. Use the separate trestle and soft packing;
do not operate or run this arrangement. The model makes no miniature working
mechanism or dynamic load-restraint claim.

Livery follows visible orange/olive colour divisions with approximate colours.
Only supported shapes/stripes are assigned. Number 110535 and plain OBA are spare
identity artwork with no invented placement. The photograph's OBA-M metadata and
BR OB001E sheet's OBA-N suffix conflict; the project keeps that discrepancy open.
Unreadable tare/capacity/branding and the unseen side are not fabricated. Design-
sheet tare/capacity values are not evidence for the actual painted lettering.

PHYSICAL VALIDATION
Follow reports/PHYSICAL_VALIDATION_SCHEDULE.txt and its CSV. Qualify resin sections,
new extension joints, wire bores, door and stanchion fits, load location, inherited
bearing/coupling interfaces, cleaning/curing, assembly and painting before a complete
production run. Geometric curve checks cover 505, 600, 900 and 1200 mm radii only;
they do not prove running capability on track, reverse curves or uneven track.
