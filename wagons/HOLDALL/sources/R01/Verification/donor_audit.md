# Norsk Hydro Holdall R01: donor inspection and compatibility

## Result

All eight requested wagon native files were located and opened read-only. No saved native error states were found. Original bytes remain unchanged across 8 archives, 2207 hashed archive members and 774 selectively extracted files. Mk3 R06 and Class 37 powered bogie P02 were also inspected as method comparators.

**No unchanged donor vehicle geometry is approved for this Holdall.** The useful inheritance is native construction, removable interfaces, linked presentations and verification methods. This conclusion preserves the distinction between an existing completed model and a compatible prototype part.

## Actual native inspection

| File | Objects | Final definitions inspected | Valid | Saved errors | File unchanged |
|---|---:|---:|---:|---:|---|
| BR_Ferry_Van_R01.FCStd | 1227 | 41 | 41 | 0 | True |
| VAA_R01.FCStd | 993 | 35 | 35 | 0 | True |
| VCA_R01.FCStd | 1235 | 32 | 32 | 0 | True |
| VBA_R01.FCStd | 966 | 33 | 33 | 0 | True |
| VEA_Vanwide_R02.FCStd | 882 | 7 | 7 | 0 | True |
| VBB_R02.FCStd | 1125 | 31 | 31 | 0 | True |
| VDA_R01.FCStd | 1289 | 32 | 32 | 0 | True |
| VGA_Native_R03.FCStd | 1685 | 22 | 22 | 0 | True |
| Mk3a_Standard_Open_R06.FCStd | 1534 | 46 | 46 | 0 | True |
| Class_37_Parametric_Powered_Bogie_P02.FCStd | 496 | 8 | 8 | 0 | True |

Counts include tagged coupons and bought references where the donor uses PartID, except VGA (22 printed definitions), VEA (7 physical definitions), Mk3 (46 component definitions) and Class37 (8 master definitions). These counts are not directly comparable part totals. No donor was regenerated or newly physically qualified.

## Compatibility decisions

| Holdall component class | Decision | Reason |
|---|---|---|
| Hood shells, seams, nesting and guides | NEW | Use native profile and hidden-joint methods; prototype hood geometry and whole-cover motion differ from fixed roofs/sliding sides. No identical part established. |
| Long frame, floor, crossmembers and pivots | NEW | Different length, four-axle support, pivot spacing and load paths. Ferry donor carries no bogie pivots. |
| Bogie carrier and cosmetic sideframes | NEW | Neither BT10 nor Co-Co powered geometry matches a production Holdall freight bogie. Wheelbase, width, suspension, load support and bearings require independent definition. |
| Pinpoint-bearing seats and replacement access | MODIFIED METHOD / NEW GEOMETRY | Reuse removable carrier/boss and coupon principle; donor 2.15 x2.8 with3.2 x0.4 flange recess (VBB/VBA) differs from Mk3 2.1 x1.8. All are unmeasured hardware trials, not accepted universal interfaces. |
| Buffers and couplings | NEW | VBB/VBA round 457 mm hydraulic and Ferry610x356 mm oval heads are donor-specific. Holdall outline, mounting and projection need separate evidence. VGA NEM/socket method can be adapted only as a model manufacturing interface. |
| Brakes, reservoirs, hoses and handbrake | NEW | Do not transfer disc/tread/dual-air-vacuum type or pipe routing from unrelated donor stock. Only native solids, separately removable packs and wire-provision methods carry over. |
| Fasteners, reinforcement, hood/structural fit coupons | MODIFIED METHOD / NEW GEOMETRY | Trial patterns are useful; actual coupon geometry must come from current Holdall interfaces or explicitly dimensioned experimental matrix. |
| Lettering and paint placement | NEW | The selected registration, Norsk Hydro-Isis identity and dated classification belong to the Holdall, not the BR family donor artwork. |

## Source methods

### D01 / VBB R02 / VBA R01

Native stock-Part primitives, expression-driven dimensions, native constrained sketches, linked assembled/exploded arrangements, explicit process and source notes. Reuse authoring method. Do not reuse the two-axle vehicle geometry as Holdall geometry.

Files: `VBB_R02_Pack/VBB_R02/source/native.py`, `BR_VBA_200586_R01_Complete_Pack/VBA_R01/source/native.py`, `BR_VBA_200586_R01_Complete_Pack/VBA_R01/source/build_vba.py`.

### D02 / VGA R03

Live Part::Polygon Nodes expressions; Part::Offset2D wall bands, common/extrusion segmentation; separate panel and fixed-roof parts; independent source/print placements; explicit resin trial parameters. Adapt profile, segmentation and service methods only. VGA circular shoulder/fixed roof and four sliding panels are not evidence of Holdall hood geometry.

Files: `VGA_R03_Complete_Project/VGA_R03/source/native.py`, `VGA_R03_Complete_Project/VGA_R03/source/body.py`, `VGA_R03_Complete_Project/VGA_R03/guide/r03/VGA_R03_Resin_Candidate_Guide.txt`.

### D03 / BR Ferry Van R01

Long removable floor, explicit equipment ledger, fixed datums, separate bought references, pair interference checks, removal-path samples and same-document edit/restore/save-close-reopen. Adapt methods. The 167.664 mm two-axle headstock span and vacuum/air equipment are not Holdall specifications.

Files: `BR_Ferry_Van_R01_Complete_Project/BR_Ferry_Van_R01/source/native.py`, `BR_Ferry_Van_R01_Complete_Project/BR_Ferry_Van_R01/source/geometry.py`, `BR_Ferry_Van_R01_Complete_Project/BR_Ferry_Van_R01/source/validate_native.py`, `BR_Ferry_Van_R01_Complete_Project/BR_Ferry_Van_R01/records/native_validation_summary.txt`.

### D04 / VAA R01 / VCA R01 / VDA R01

Separate cosmetic suspension from bought-wheel bearing interfaces, nominal axle envelopes, reversible underframe servicing and documented method/reuse distinctions. Method only. Leaf suspension and the disc/tread equipment of these two-axle vans do not establish a bogie Holdall brake system.

Files: `BR_VAA_200116_R01_Complete_Pack/VAA_R01/source/build_vaa.py`, `BR_VCA_R01_Complete_Pack/VCA_R01/source/build_vca.py`, `BR_VDA_210283_R01_Pack/VDA_R01/source/build_vda.py`.

### D05 / VEA Vanwide R02

Native parted model, selective running-gear details, actual export-fault investigation. No unchanged geometry; compact 40 mm wheelbase van differs fundamentally.

Files: `VEA_Vanwide_R02_Complete/VEA_Vanwide_R02/source/build_vea.py`, `VEA_Vanwide_R02_Complete/VEA_Vanwide_R02/source/build_running_gear.py`, `VEA_Vanwide_R02_Complete/VEA_Vanwide_R02/evidence/final_validation.json`.

### D06 / Mk3 R06 / retained R04 BT10 carrier

Local full-depth bearing bosses with thinner cosmetic webs, M2 pivot, replaceable NEM drawbar, explicit yaw inspection. Method comparator only. BT10 wheelbase 34.120735 mm, carrier/suspension structure and passenger body support differ from the requested freight bogie.

Files: `bogie_method/Mk3a_Standard_Open_R06.FCStd`, `bogie_method/Mk3_R04_Compact_Carrier_Guide.pdf`.

### D07 / Class 37 powered bogie P02

Separate bearing and gear-carrier concept; native read-only snapshot. Reject for unchanged reuse. Three powered axles, 54 mm total wheelbase, 5 x 2 x 2.5 mm bearings; two Part::Part2DObjectPython gear profiles are present and were not recompute-certified here.

Files: `bogie_method/Class_37_Parametric_Powered_Bogie_P02.FCStd`.

## Dimensional interface comparison

| Donor | Wheel / axle mm | Bearing seat trial mm | Other distinction |
|---|---|---|---|
| VBB R02 / VBA R01 / VAA R01 / VCA R01 | 12.5 / 26 | 2.15 diameter x 2.8 deep; flange 3.2 x 0.4 | Mouth spacing22; M1.6 removable blocks; 0.15 per-side joints |
| VDA R01 | 11.5 / 24.5 | 2.15 x2.8; flange3.2x0.4 | PS34 candidate; mouth spacing20.5 |
| BR Ferry Van R01 | 13.1 /26 | 2.15x2.8; flange3.2x0.4 | 167.664 mm headstock length; 104.987 mm two-axle wheelbase |
| VGA R03 | 12.0 /26 | 2.20x2.60; carrier gap22.82 | NEM model socket3.20x1.75x7.10; ceiling8.50; swing15 degrees each way |
| VEA Vanwide R02 | 12.4934 / nominal26.2 bearing spacing | 2.0x1.5 | 40.0 mm wheelbase; different hydraulic buffers |
| Mk3 R06 BT10 | 11.9948 /26 | 2.10x1.80 | Bogie wheelbase34.1207; frame width30; pivot2.30; local boss4.40 |
| Class37 P02 | 14.3333 /20 | 5.10 seat for5x2x2.5 bearing | Three driven axles,54 mm total wheelbase; Python gear-profile objects |

These are the actual donor controls and records, not proposed universal standard fits. Physical hardware was not measured here.

## Qualifications and reusable lessons

- No unchanged donor vehicle solid is authorised by this audit. Root must record actual final Holdall component decisions separately.
- VBA and VAA hardware records supersede the looser context recollection: wheel target12.5 mm/26 mm axle; VDA uses PS34 11.5 mm/24.5 mm axle. Neither establishes Holdall hardware.
- VBB R02 targeted RivetDiameter/RecessWidth tests reset by discarding unsaved edits and reopening; they explicitly did not prove reverse editing in the same document. Ferry/VBA later verification is the stronger pattern to use.
- All eight named wagon donor files opened with no saved native error states. Inspected final definitions were valid; this is not a fresh recompute/reprint certification of donors.
- The VGA and Mk3 documents contain a reference Mesh::Feature, distinguishable from their native printable geometry. None of the eight wagon donors contains Python feature objects.
- Exact physical wheelset/bearing/coupling fits, resin exposure/shrinkage and track-running remain NOT RUN in the donor records. Existing digital PASS must not be treated as a hardware-qualified fit.
- Do not copy VBB/VBA circular roof section helper for the production Holdall cross-section without independent source support. VGA live polygon Nodes method is a more suitable native building block if the source section is faceted.
- Source sheets carry inferred/manufacturing values as well as published values. An alias being editable does not make its baseline a measured prototype dimension.

## Preservation and evidence

Full archive/member hashes: `donor_preservation_before.json`. Completed byte comparison: `donor_preservation_after.json`. Native source object types, component bounds, volumes and controls: `native_donor_inspection.json` and `native_extra_donor_inspection.json`. The audit is independent of the eventual Holdall build and must not be represented as its verification.
