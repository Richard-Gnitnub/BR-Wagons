BR BBA R01
OO 1:76.2 | Detailed native engineering candidate | 27 November 2026

START HERE

Open BR_BBA_R01.FCStd in stock FreeCAD 1.0 or a compatible later version.
The saved file contains the native construction and all source-linked assembly
and exploded instances. It does not require a custom Python proxy or the build
scripts for normal editing. The illustrated engineering guide is in docs/.

HISTORICAL RELEASE GATE

This is a detailed BB001B-family reconstruction with 910570 as the working
identity. The examined individual photograph is Ebbw Junction, 9 September
1980. Its detailed condition in 1987–89 has NOT been verified. BB001F is also
recorded for this vehicle, but the code chronology and structural differences
remain unresolved. Do not describe this delivery as a proven 1988 portrait.
See records/prototype_identity.json and docs/Prototype_and_Evidence.txt.

Original BR BB001B Issue 2 and the Colin Craig BB001B drawing were actually
examined. Works general arrangements F-S-7452 and F-S-7465 were referenced
but NOT obtained or examined. Copyrighted photographs and drawings are linked
in references/source_register.csv and have not been redistributed.

MODEL AND HARDWARE

The model is unloaded. It has a structural open inner chassis, four visible
solebar sections, four perforated deck combs with bought-metal mesh references,
independent end structures, new FBT6A bogies, air-disc equipment, buffers,
repairable small parts and removable swing arms with trial NEM sockets. Bought wheel,
bearing and wire references are not resin printing instructions. No donor
physical geometry was copied into the BBA. Donor preservation records are
included under records/provenance/.

The wheelset design basis is Dapol 4A-003-002: 12.5 mm tread, 26 mm pinpoint
axle and 14.4 +/-0.1 mm back-to-back. The bearing candidate is 3SMR MU23,
nominal 2 mm body, 3 mm flange and supplier-listed 2.5 mm length. The CAD treats
that length as overall, but whether the supplier includes the flange is
unconfirmed. The saved BearingBodyLength alias uses the shorthand 'supplier
overall length'; this note qualifies that wording as an unmeasured interpretation.
Unpublished profiles and all printed fits remain provisional. Use the supplied
coupons first.

NATIVE EDITING

1. Keep a copy of the delivered baseline before editing.
2. Open Parameters. Yellow value cells are direct inputs. Blue cells contain
   formulae: some are derived geometry controls, while LengthOverBuffers and
   InsideLength report dimensions calculated from the driving inputs. Grey
   cells are informational or unused in this release: Scale, FasciaMountZ,
   SideBearerOffset, SideBearerRockGap, StanchionHeight and StanchionWire.
   Those six grey fields and the two blue reporting values are the eight
   non-independent aliases; do not treat them as separate geometry controls.
   Changing Scale alone is not a reliable conversion to another scale.
   Evidence/meaning columns and records/parameter_usage.csv identify actual
   dependencies. Preserve a formula unless you intend to change that relation.
3. Change a driving value, then use FreeCAD's ordinary Recompute command.
   The fine perforated deck can make a complete recompute take several minutes.
4. Keep source definitions and construction hidden for the assembled view.
   Show Assembled, Exploded or BogieExploded individually. They are App::Link
   instances of the same definitions. Explosion controls change placements only.
5. Inspect interfaces after an edit. The tested local changes do not certify
   arbitrary resizing or a different historical production variant.

Coordinate system: X longitudinal, positive towards end B; Y transverse;
Z above rail. The body centre is X0/Y0. Bogie definitions use X0 at their pivot,
with positive X towards their nearest wagon end. The end-A assembly rotates
the same bogie definitions 180 degrees. All model coordinates are millimetres.

PACKAGE MAP

BR_BBA_R01.FCStd             Editable native master
source/                     Complete authoring, export, checking and report code
exports/                    Assembled BR_BBA_R01_Assembly.step
exports/step_parts/         Individual component STEP files
exports/assembly_meshes/    Source-datum inspection/reference meshes, not print orientation
exports/resin/, fdm/        Individual print-oriented STL meshes
exports/3mf_parts/          Geometry-only individual parts
exports/3mf_layouts/        Numbered geometry-only process layouts
views/                      Actual-model assembled, exploded, detail and orthos
artwork/                    Vector marking candidates and metal-mesh templates
records/                    Dimensions, parts, provenance and measured checks
docs/                       Illustrated guide and complete supporting instructions
references/                 Source register and the supplied R01 reference pack
verification_inputs/        Measured verification inputs, not production models
SHA256SUMS.txt               Per-file checksums for this package

Read records/component_manifest.json for quantities, source object names and reference
status. Quantity and reference flags govern which components are printable;
an assembly inspection mesh is not an instruction to print bought hardware.
The export manifest records the exact rigid print orientations. The
3MF files contain geometry and placement only: no supports, rafts, exposure,
printer profile, toolpaths or certified material settings.

VERIFICATION LIMITS

PASS means the stated check passed by the stated method. It is not a blanket
manufacturing or historical certification. FAIL identifies an unmet criterion
or adverse geometric scenario. NOT RUN means an unperformed check; NOT
APPLICABLE means the check does not apply to that item.

Physical printing, curing, painting, assembly, hardware fit, loading, mass
tuning and track running are NOT RUN. A finite native curve sweep is not a
continuous collision proof or a running trial. Tight reverse curves and buffer
interaction need particular attention. Coupler choice, retention and reach
require a real sample and gauge check.

The accepted donor files were preserved. This project occupies its own folder
and does not replace the Holdall, Ferry Van, VBB, VBA, VGA or steel-related work.
