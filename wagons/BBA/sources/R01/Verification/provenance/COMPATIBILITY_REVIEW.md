# BBA R01: donor inspection and compatibility review

27 November 2026. Scope: files actually retrieved and extracted for this BBA task; no donor file was edited. The BR 3D Modelling Standard R01 text and its 16-page companion PDF were read. The native audit JSON records the exact saved object types, parameters, file hashes and readback findings. An earlier attempted broad audit failed while serialising a FreeCAD Quantity; it did not save a donor. The corrected audit records quantities as strings. Existing verification reports were read as historical records, not rerun or promoted into BBA results.

## Inspected packages

| Donor | Actual master inspected | Evidence consulted | Scope for BBA |
|---|---|---|---|
| Norsk Hydro Holdall R01, engineering candidate | `Norsk_Hydro_Holdall_R01.FCStd` from the package under `Norsk_Hydro_Holdall_R01_Engineering_Candidate_350ef7f0` | Source modules, current README, manifest, native/export/regeneration reports, parameter inventory, manufacturing and curve notes | Native authoring, long-frame splices, replaceable bearing carriers, shoulder retention, three-point body support, linked views, readback and regeneration methods |
| BR Ferry Van R01 | `BR_Ferry_Van_R01.FCStd` | Source, README, build/parameter/component records and consolidated verification | Long body/frame layout, removable equipment, explicit access paths, native convex buffer methods, complete report and export audit workflow |
| VBB R02 | `VBB_R02.FCStd` | Source, R02 guide, README, native and targeted verification records | Fine detail conventions, separate resin/FDM architecture, qualified cosmetic detail, physical test coupons and explicit fit meanings |
| VBA R01 | `VBA_R01.FCStd` | Build source, parameter inventory, native/export/regeneration and artwork reports | Disc-brake representation method, separate functional bearings/cosmetic suspension, component contacts/access checks, native linked arrangements |
| VGA R03 | `CAD/VGA_Native_R03.FCStd` plus resin trial pack | Complete source, reproduction notes, component map, resin candidate guide and coupon instructions | Native expression-driven polygons, removable panels, resin details/coupons and process-specific geometry review |

The root Library search found no matching BAA, BDA or BBA project title. This establishes only that those searches returned no match. It does not certify the non-existence of every possible steel-wagon file.

## Decisions: preserve methods, re-establish dimensions

No donor physical component has demonstrated unchanged compatibility with the selected BBA. The final BBA component register should therefore identify all its structural members, deck, ends, FBT6A frames, suspension, brake machinery, buffers and securing fittings as **entirely new geometry**, except where a separate shape-by-shape compatibility check is actually completed. Copying an authoring helper or applying the same mechanical principle does not make the component itself reused.

### Holdall

The candidate's frame length is 256.167979 mm, bogie centres 194.488189 mm and bogie wheelbase 23.622047 mm. These do not match the BBA's stated 200 mm headstock length, 146.010499 mm centres or 26.246719 mm wheelbase. Its body has enclosed sliding hoods, and the visible bogie construction is an inferred leaf-spring family form. The exact bogie subtype remains unresolved. The source calls its hidden clasp brake reconstruction provisional. Neither this bogie geometry nor its brake gear is an FBT6A donor.

The mechanical principles are useful. One bogie supports the body through two side pads and the other through a central seat, creating three effective body contacts. The shoulder is 3.0 mm diameter, its bore 3.2 mm, and retained axial freedom 0.15 mm total. These are design proposals, not measured physical fits. Independent side bearing carriers are held with M1.6 screws; removing one carrier releases wheelsets and allows bearing replacement. Its two separate 20 x 4.8 x 1.5 mm splice plates each have two annular locating pegs and jointly use four M2 screws. A BBA version must move these joints beneath appropriate deck/support structure and recheck the exposed underframe.

The Holdall's bearing assumptions are explicitly provisional: 22 mm bearing-mouth separation; 2.0 mm cup body diameter; 2.4 mm body depth; 3.2 mm flange diameter; 0.4 mm flange thickness; 0.15 mm diametral bore allowance and 0.15 mm total depth allowance. Cup cone depth and resulting endplay have not been physically measured. They cannot establish the BBA's bought bearing interface.

Its current README warns that the assumed socket placement and Kadee No.18 reference yield only 2.26 mm straight buffer gap, which does not match the successful virtual 6/8 mm gap cases. That is a useful lesson: distinguish the swept rigid-link assumption from a named coupler's actual reach, seating, centring and retention.

The Holdall's historical gate remains open: the selected 1988 photograph's pixels and original diagram were not obtained. That qualification is explicit in the real package. Its successful CAD checks therefore do not certify a particular 1988 vehicle's geometry.

### Ferry van

The actual master represents B787148, visibly VJX at Willesden on 28 June 1986. It is a two-axle ferry van, not a bogie steel carrier. Its running gear, wheelbase, enclosed body, brake equipment and ferry fittings are not BBA geometry donors. Its source and reports do demonstrate separately retained body/floor, bearing carriers, brake packs, roof access, convex buffer construction and exact native/mesh/STEP readback methods.

The Ferry report keeps wheelset/roof removal sweeps, nominal screw access, static hardware envelopes and physical running separate. It also distinguishes saved GUI metadata from a successful OpenGL opening-view inspection. Follow these boundaries when recording BBA checks.

### VBB and VBA

Both use independent removable bearing blocks, cosmetic suspension and exposed channel sections. VBB is an unnumbered representative production-family model, so its status must not be turned into an individual prototype authority. VBA is a selected numbered wagon with further qualified hidden equipment. Neither has FBT6A bogies.

VBA contains a useful independent cosmetic brake-disc method. Its illustrative rotor diameter is 9.2 mm, thickness 0.2 mm, axial gap from the bearing carrier 0.15 mm and radial clearance around the axle 0.7 mm. These dimensions are not evidence for an FBT6A. The method can be adapted after the BBA disc and calliper geometry is reconstructed from its own sources.

VBB's 0.15 mm per-side joint convention, small detail coupons, separate bought metal pipe/coupling references and inward wall thickening are transferable conventions. The pack confirms no physical resin/fit/running test. R02's six unchanged FDM meshes retained specific earlier diagnostic slice results through exact hash comparison; those diagnostics do not transfer to any new BBA mesh.

### VGA

VGA R03 has one preserved aligned original mesh as reference. The saved construction uses native expression-driven polygons, extrusions, offsets, primitives, Booleans and links. Its resin trial pack contains geometry candidates, not a supported PreForm job. The instructions require first testing the fit/detail matrices and reviewing cured/painted detail. Local dimensional correction should edit the native interface; a blanket scale factor would alter correct geometry.

## Useful reusable software patterns

All paths below are inside the read-only extracted copies in `donor_audit/`; copy any code into the separate BBA source tree before changing it.

- `Norsk_Hydro_Holdall_R01_Complete_Project/Norsk_Hydro_Holdall_R01/source/native.py`: saved spreadsheet expressions; native primitives, cuts, fusions, polygons, extrusions and App::Links. `poly3()` uses expression-driven polygon Nodes. `poly()` uses Block constraints; that makes an outline constrained but not dimensionally driven, so use it only for fixed local outlines and add real dimensional sketches for BBA's driving sections.
- Same directory, `holdall_chassis.py`: splice, shoulder, washers, contact pads and pivoted drawbar construction. Re-establish all dimensions and physical compatibility.
- Same directory, `holdall_bogies.py`: mechanical service architecture only. Exclude its visible leaf-spring frame and clasp brakes.
- Same directory, `export_holdall.py`, `verify_exports.py`, `verify_regeneration.py`, `curve_assessment.py`: explicit absolute mesh tolerances, actual output readback, clean source regeneration and careful curve-check reporting.
- Same directory, `configure_view.py`: saves actual native GUI metadata, then merges only GUI members while preserving native payload. This prevents a metadata operation from silently changing hash-bound native BReps. The original script is Holdall-specific and needs BBA names/materials/camera adaptation.
- `BR_VBA_200586_R01_Complete_Pack/VBA_R01/source/vba_chassis.py`: distinct cosmetic discs, functional carriers, mechanical clearances and service access.
- `BR_Ferry_Van_R01_Complete_Project/BR_Ferry_Van_R01/source/validate_3mf.py`: independent geometry-only 3MF validation.
- `VGA_R03_Complete_Project/VGA_R03/source/validate_resin_details.py` and `resin_coupons.py`: local feature analysis and coupons; they do not certify supports or exposure settings.

The BBA source should credit any copied helper by source path and donor hash. The BBA native document must not depend on these extracted donor folders for ordinary recompute or regeneration.

## Manufacturing carry-over

The records consistently name Formlabs Form Studio 1 for visible resin parts and X1C for concealed structural parts. Form Studio 1's 200 x 125 x 235 mm nominal envelope is recorded. Alpha Model Resin V1 at 50 micrometres is a proposed resin trial, not confirmation of installed material. Likewise X1C unfilled PLA, 0.4 mm nozzle and 0.12 mm layers are functional-part proposals; the fine-detail profile retains 0.2 mm/0.08 mm as a starting option. None is a validated BBA process.

The BBA parts must receive their own orientation/support margin assessment. Its 200 mm bare frame may just equal one nominal bed dimension, which leaves no allowance for a raft, supports or handling. Hidden joints or a qualified angled arrangement are needed. Hardware and process coupons must remain NOT RUN until physically completed.

## Preservation

`donor_preservation.json` records before/after SHA-256 for every retrieved donor file, plus hashes for the extracted native masters. Original archive bytes and extracted masters were never saved by FreeCAD. Source helpers were read, not changed. Copies created under `donor_audit/` are working evidence; the Library originals were not replaced, renamed or deleted. The audit does not make a physical printing or running claim.

## Completed saved-native readback

All five final masters opened successfully in stock FreeCAD 1.0.0. No invalid saved solid shapes, document error states or Python-proxy dependencies were found. This audit did not force full recompute or repeat donor parameter changes; donor verification claims remain bound to their own delivered reports. All audited source bytes remained unchanged.

| Donor | Saved objects | App::Links | Fully constrained sketches | Invalid saved solids |
|---|---:|---:|---:|---:|
| Holdall | 974 | 161 | 0 / 0 | 0 |
| Ferry | 1227 | 74 | 46 / 46 | 0 |
| VBB | 1125 | 58 | 42 / 42 | 0 |
| VBA | 966 | 56 | 38 / 38 | 0 |
| VGA | 1685 | 640 | 1 / 1 | 0 |

Holdall has no Sketcher objects; its 49 native polygons are live expression-driven geometry, not sketches. VGA retains one aligned original Mesh::Feature as reference; no mesh-primary construction is inferred from its presence. All 12 retrieved donor input files and all five extracted master files passed before/after SHA-256 comparison.
