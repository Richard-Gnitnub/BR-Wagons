# Existing van audit for BR Ferry Van R01

Audit date: 25 November 2026. Scope: read the actual reference standard, extract all seven delivered donor archives, inspect their native documents, build sources and engineering records, and identify transferable methods. No donor file was edited or saved. This is an inspection of existing work, not a claim to have newly built or requalified any donor.

## Construction standard

The actual `BR_3D_Modelling_Standard_R01.txt` and its complete pack were located and read. Core sections 00–08 and the Fine-Detail Railway Models profile in section 09 apply. The user’s current resin-first instruction overrides the profile’s older FDM starting process. The pack does not prescribe universal wall thicknesses, part counts or clearances.

Mandatory relevant requirements are:

- Establish a specific subject, dated condition, scale, axes and origin before building. Separate published/measured dimensions, inference and manufacturing adjustments.
- Derive the new vehicle’s principal form from its own evidence. Previous model geometry is not an automatic authority.
- Build printable parts with saved native FreeCAD features and live expressions. Ordinary editing must not depend on a builder, imported replacement mesh or unavailable Python proxy.
- Test at least a meaningful geometric control and a thickness/interface control by changing them, recomputing and measuring the geometry. Restore the same document, save, close and reopen. Check that linked arrangements follow the definitions.
- Use authoritative component definitions and linked assembled/exploded arrangements. Explosion changes presentation only.
- Define joints and hardware interfaces explicitly; distinguish per-side, radial, diametral and total allowances. Provide useful fit coupons and practical access for servicing.
- Verify shape validity, intended connectivity, critical local thicknesses, clearances, actual exported mesh/STEP readback, source reproduction and delivered file reopening. Scope sampled checks honestly.
- Keep native surface geometry, display tessellation and export meshing separate. Display starts at **0.01% View Deviation / 5° Angular Deflection**. Standard export starts at **0.01 mm absolute / 5°**, selective finer export at **0.005 mm / 2°**. Use `Relative=False` and convert degrees to radians in MeshPart.
- Record the actual FreeCAD/exporter versions and PASS / FAIL / NOT RUN / NOT APPLICABLE. Slicer jobs and physical results require actual evidence; geometry-only 3MF is not a prepared print job.

## Existing projects and principal geometry

The dimensions below come from the actual delivered manifests or verification records, checked against saved parameter values. They describe donor models, not the ferry van. Extra displayed decimal places preserve scale conversion rather than imply prototype survey accuracy. Width is the stated maximum roof/body/fittings envelope; body-wall width may differ.

| Existing model | Length over headstocks mm | Length over buffers mm | Wheelbase mm | Maximum width mm | Rail to roof mm | Existing construction |
|---|---:|---:|---:|---:|---:|---|
| VBB R02 | 134.003 | 147.651 | 83.005 | 35.328 | 49.160 | 25 physical printed parts; two additional coupons; unnumbered production family representation |
| VBA R01 | 134.003 | 147.651 | 83.005 | 35.328 | 49.160 | 25 physical printed parts; five coupons; 200586 dated photographic condition |
| VAA R01 | 134.003 | 147.651 | 83.005 | 35.328 | 49.160 | 27 physical printed parts including separate ventilators; five coupons |
| VCA R01 | 134.003 | 147.651 | 83.005 | 35.328 | 49.160 | 25 physical printed parts; four coupons; qualified livery study, not a fully established 1980s identity |
| VDA R01 | 133.990 | 147.638 | 82.940 | 35.328 | 49.147 | 25 physical printed parts; four coupons; its own 210283 geometry and equipment |
| VEA Vanwide R02 | 70.000 | 86.273 | 40.000 | 33.990 | 47.283 | Ten physical instances from seven unique printable definitions; representative VE001B condition |
| VGA R03 | 168.241 | 184.514 | 118.110 | 35.827 | 50.840 | 22 assembly parts and nine fit/detail coupons; unnumbered VG001C resin design candidate |

VBB/VBA/VAA/VCA all use a 34.2 mm inferred plain wall width under the 35.328 mm roof envelope. Their roof rise controls are deliberately different: VBB 5.40, VBA/VAA 5.80 and VCA 5.59 mm. VDA uses 6.15 mm. These are circular approximations with qualified drawing/photographic evidence, not interchangeable prototype radii.

## Body, framing and roof compatibility

**VBB R02 and VBA R01 provide the principal construction and assembly methods.** Their native helper `source/native.py` is byte-identical (SHA-256 `30fe0c6fba1f64f6c70120869aae17ab9db787329538a42f65008f0b77a647da`), as are the helper copies in VAA, VCA and VDA. It offers spreadsheet aliases, native Part primitives/booleans, constrained sketches, extrusions and links. Copying these authoring methods does not copy a wagon shape.

VBB/VBA have two large full-length sliding leaves per side, seven intermediate horizontal ribs and recessed operating wells. VCA has central sliding doors between fixed outer panels. VDA has six leaves per side with different operating and external end framing. VEA is a short Vanwide with characteristic end ribs/bonnet and door mechanisms. VGA’s sliding sides include curved shoulders and a narrow fixed roof. None establishes diagram 1/227’s panel layout, door apertures, diagonal framing, ends or operating gear.

Use new ferry-van body, doors, framing, end and roof definitions. The VBB/VBA method of a removable analytical roof, hidden locators, inward wall allowance and separately painted parts is suitable to adapt after the ferry profile has been established. It is not a reason to retain any donor radius, rib count, seam position or paint boundary. Independent controls for the two sides and ends help preserve actual asymmetry; VBB/VBA already separate handed handbrake controls and qualify unseen-side inferences.

## Underframe, running gear and braking compatibility

VBB/VBA’s 134.003 mm frame and 83.005 mm wheelbase must not be stretched into the ferry design. The longer frame needs its own solebar/headstock sections, cross-members, floor supports and equipment locations. New functional floor and running-gear carrier geometry can use the established screw-retained servicing method.

VBB R02 records FAT4 UIC suspension and air block/tread brakes for the production-family model, with a through-vacuum pipe represented separately. VBA R01 uses long-link suspension and wheel-face air-disc appearance. VAA has a qualified double-link appearance; VCA/VDA have long-link/disc arrangements. These are distinct prototypes and do not establish ferry suspension, Bruninghaus conversion state or brake systems. VEA’s compact long-link arrangement and VGA’s clasp-braked arrangement are further distinct cases.

VBB/VBA/VAA/VCA nominal wheelsets are 12.5 mm tread on 26 × 2 mm axles; VDA uses a declared 11.5 mm wheel and 24.5 mm axle candidate. VGA uses 12 mm wheels, 26 mm axles, a 14.5 mm back-to-back envelope assumption and explicit flange-envelope assumptions. None is measured user hardware. The ferry’s wheel diameter, flange clearance, axle length and bearing convention must be selected against the ferry drawing and bought-item information.

The VBB/VBA bearing blocks provide four removable FDM cup-bearing carriers, with 2.15 mm nominal bore, 2.8 mm nominal depth, 3.2 × 0.4 mm flange recess and 22 mm inner-mouth spacing. These remain trial interfaces. Their three-seat coupon offers 2.05 / 2.15 / 2.25 mm bores. Reuse the coupon or interface unchanged only if the actual ferry carrier convention and selected bearing justify those same values; otherwise classify it as modified or new. A CAD equality check does not validate an unmeasured bearing cone or axle endplay.

VBB/VBA body retention uses four M1.6 fixings at X ±54, Y ±12.6 mm, with captive nuts in accessible resin feet and a removable FDM floor. The architecture is useful; the ferry’s fixing stations and screw stack need redesign around its own wheelbase, framing and service paths. The supplied donor screw diameters and nut pockets are nominal trial values. VBA’s actual carrier-floor slice and roof-fit strips are useful coupon methods.

VBB-family buffers are 457 mm prototype heads and 520 mm projection, with 1,714 mm transverse centres and 1,054 mm rail height. VDA has different height/spacing despite sharing local buffer appearance. VEA uses a smaller buffer head; VGA uses 620 mm projection and 1,750 mm centres. No complete buffer can be approved for unchanged ferry reuse without the ferry’s own equipment/dimension comparison.

VBB/VBA screw couplings and pipework are bought/formed reference geometry, not working printed fittings. Their rectangular coupling pilot and schematic hose bends do not qualify actual retention, articulation or ferry hose routing. The ferry must distinguish operating vacuum and air gear, through pipes and removed equipment from dated sources. Do not transfer VBA cosmetic disc packs or VBB through-vacuum routes merely because the models look similar.

## Long-wheelbase and serviceability methods

VGA R03 is a useful verification precedent. Its `source/measure_model.py` constructs circular-track chord geometry; `validation/curve_assessment.json` records axle angle, centre inward throw and end outward throw for a 118.110 mm wheelbase and 184.514 mm over-buffer span. Its 571.5 mm example gives about 5.93° axle attack and 3.06 mm centre inward throw. The record explicitly leaves the proven minimum running radius unset. A schematic coupling sweep does not establish wheel/rail behaviour, buffer locking, reverse curves or compatibility with an unmeasured coupling head.

Apply the same calculation to the ferry’s actual model dimensions, with clearly labelled radius assumptions and bought-component envelopes. Do not reuse VGA’s numerical results as ferry acceptance. For the new model check removable wheelset/carrier paths, axle/flange envelopes and access to retaining screws; make any compensation or pivoting mechanism an explicit mechanical design rather than an inferred property of static cosmetic suspension.

## Manufacturing information actually recorded

Recent donor records consistently target Formlabs Form Studio 1, 200 × 125 × 235 mm, for visible resin parts, with Alpha Model Resin V1 at 50 µm as a proposed first trial and 30 µm as a comparison. The installed material and cured dimensional behaviour remain unconfirmed. Bambu Lab X1C hidden functional parts commonly use unfilled PLA, 0.4 mm nozzle and 0.12 mm layers as provisional trials; the older Fine-Detail profile specifies 0.2 mm / 0.08 mm as a starting point. No global shrinkage multiplier is established.

VBB-family shells commonly start at 0.9 mm wall and 0.8 mm radial roof wall with 0.15 mm clearance per side. VGA retains 1.4 mm broad panels and a 1.8 mm floor. These are design choices for those geometries, not mandatory ferry values or demonstrated resin minimum features. Broad ferry panels and long roof parts require their own support/orientation/stiffness judgement and fit samples.

Physical printing, washing, curing, fit, transfer application and running remain NOT RUN for the reviewed donor records. VBB includes a restricted historical PrusaSlicer diagnostic for identical FDM parts, and VGA has actual 3MF import and independent geometric section diagnostics. Neither certifies a Form Studio resin job for new ferry geometry.

## Native inspection and evidence limits

Fresh inspection uses stock FreeCAD 1.0.0 / OCCT 7.8.1 to open each master, perform ordinary recompute, inspect error states, native object types, linked sources, parameters and final solids, then close without saving. File hashes before/after confirm unchanged masters. Individual `donor_native_*.json` reports carry the exact measured records. Detailed parameter mutation tests, interference sweeps and export validations found inside the donor archives are historical donor evidence; they were read, not rerun as a new certification.

VGA’s original source mesh is retained as a hidden reference. Its printed geometry is built from native features. Its parameter architecture uses native property containers (`D`, `Fit`, `BodyDetails`, `UFrame`, `ResinCouponControls`, `AssemblyControls`), not a spreadsheet; the property-control inspection is in `donor_native_VGA_property_controls.json`. Verification-only values such as minimum radius and sweep limit should not be presented as controls that change the saved shape.

## Reproduction and implementation cautions

Use the supplied VBA source pattern as the principal starting method. The VBA source contains clean-output build support and a separate regeneration comparator. It records zero bidirectional Boolean differences between delivered and rebuilt definitions, without claiming byte-identical FCStd files. This is stronger evidence than a successful script exit alone.

The VBB source explicitly distinguishes forward edit trials followed by baseline reopening from same-session reverse recompute; the new task requires the latter restoration/save/reopen demonstration. Do not inherit the narrower historical test as satisfying the new requirement.

Several builders assume Linux FreeCAD modules at `/usr/lib/freecad-python3/lib`; VGA has a fallback to `/usr/lib/freecad/lib`. This is a build-time location, not a saved-document dependency. The new project should document and test its own invocation and avoid requiring an absolute donor path.

Dense native fastener fields slow recompute: VBB reported approximately 71–76 seconds for selected detail trials and VCA approximately 197 seconds for one body correction. Do not copy thousands of decorative heads without source evidence. Native editability and supported detail matter more than a high feature count.

VBB fixed a squared-units expression that reparsed differently after reopening. Prefer explicit dimensionally consistent expressions and test reopen. VEA separately corrected actual STEP roundtrip faults involving surface parameterisation; its `source/export_step.py` is a diagnostic precedent if a native-valid part fails export, not a reason to claim every exporter works unchanged.

## Ferry reuse decision

At this inspection stage, **no donor physical component is approved for unchanged reuse**. All visible body, roof, frame, suspension, brakes and equipment should be new ferry definitions unless subsequent ferry evidence establishes a specific match. A modified hidden carrier, fixing system or coupon may retain a demonstrated donor method while recording revised dimensions and continued hardware uncertainty. Each actual final ferry component must receive its own source and decision in the component register.

The seven existing models are built projects and remain preserved. Their source files, native masters and evidence are available for this project; none should be described as an unbuilt next subject.

## Fresh inspection outcome

All seven native masters opened and recomputed without an error or invalid-object state. No custom Python geometry proxy was found. The actual files were closed without saving and retained their pre-inspection SHA-256 hashes.

| Model | Objects | Native expressions | App links | Parameters or property controls inspected | Fresh inspection |
|---|---:|---:|---:|---:|---|
| VBB R02 | 1,125 | 8,386 | 58 | 89 spreadsheet aliases | PASS |
| VBA R01 | 966 | 3,726 | 56 | 100 spreadsheet aliases | PASS |
| VAA R01 | 993 | 3,933 | 60 | 109 spreadsheet aliases | PASS |
| VCA R01 | 1,235 | 13,440 | 56 | 101 spreadsheet aliases | PASS |
| VDA R01 | 1,289 | 8,590 | 56 | 104 spreadsheet aliases | PASS |
| VEA Vanwide R02 | 882 | 1,460 | 20 | 38 spreadsheet aliases | PASS |
| VGA R03 | 1,685 | 4,848 | 640 | 213 properties including derived/reference values | PASS |

Counts do not imply that every parameter is a useful driving control. Expression-reference records distinguish linked values from informational and analysis-only values. VGA's link count includes internal repeated detail as well as presentation. A targeted supplemental check found all 22 VGA physical printed instances and all nine coupons valid single solids. The other donor inspection records identify each checked definition explicitly.

All **1,958 extracted files** across the seven donor projects and reference pack matched their preserved archive members by SHA-256 after inspection. The full checks are recorded in `donor_archive_integrity.json`; `donor_source_evidence_ledger.json` records the exact source/record bytes used for this audit. `donor_reuse_plan.csv` supplies the initial ferry component decisions, to be reconciled to the actual final ferry component IDs.
