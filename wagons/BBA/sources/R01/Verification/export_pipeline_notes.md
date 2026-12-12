# Export and readback method

The editable native model remains the source of the exported geometry. The exporter loads the saved `BR_BBA_R01.FCStd` and `records/component_manifest.json`. The verifier uses the resulting `records/export_manifest.json` and remeasures its component and assembly targets against the native file in the parts stage. Neither script saves, heals or replaces the master; native SHA-256 identity is checked throughout.

Run from the project directory on the verified Linux FreeCAD installation:

```bash
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_bba.py --root .
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_exports.py --root .
```

The scripts use stock FreeCAD, Part, Mesh and MeshPart modules. The verifier additionally uses NumPy. The tested installation is FreeCAD 1.0.0 under `/usr/lib/freecad/lib`. An installation at a different location may require the Python module path to be adjusted. No custom Python proxy is required for ordinary native editing or recomputation.

## Manifest contract

The component manifest is a list of records, or a mapping containing a `parts` list. Every component requires `id`, `object_name` and `process`. The remaining supported fields include `reference`, `coupon`, `quantity`, `group`, `colour`, and `instances`. An instance specifies the saved native object's `name` and its presentation `role`; only `assembled` instances enter the assembled STEP. Exploded instances remain linked in the native file and do not duplicate physical quantities.

`object_name` identifies the native definition. `quantity` specifies the number of physical copies in the geometry layouts; if omitted, the exporter uses the number of assembled occurrences, with a minimum of one. References and processes other than RESIN or FDM do not receive print STL or layout placements. Coupons receive separate print files and layout quantities but do not enter the assembled wagon STEP.

## Files and coordinate systems

Component STEP files retain their native datums. The assembled STEP evaluates each saved assembled occurrence into a temporary export document, because the headless stock STEP exporter can omit raw `App::Link` objects. This temporary evaluation does not replace or modify the native linked model.

Assembly STL files retain the definition coordinates for reproducible rendering. Print STL files receive the recorded rigid rotation and translation to a zero minimum XYZ. Individual 3MF files contain precisely the indexed vertices and faces decoded from the actual saved print STL. Each plate 3MF stores one mesh resource per actual component definition and uses repeated build items with translation matrices for quantities. It does not duplicate a mesh resource for every physical copy. Both export and readback stream the XML to avoid retaining a complete multi-million-element document tree.

Tessellation uses absolute linear deflection of 0.01 mm and angular deflection of 5 degrees. Components whose names identify coils use 0.005 mm and 5 degrees. The latter retains a tighter linear target without creating unnecessarily dense meshes for the approximately 0.36 mm cosmetic wire. These are explicit meshing targets, not a claim that maximum surface error has been independently measured. The native helical surfaces remain editable. Removing a cached triangulation before tessellation does not alter the exact native surfaces. No mesh repair is applied. Coil coupon strength and actual printed appearance remain NOT RUN.

## Candidate orientations and reserved envelopes

The core is inverted about X so that its planar top face becomes the bed face. Bearing carriers and their interface coupons put the bearing axis vertically; the L and R carriers receive opposite rotations. The bolster uses its flat underside. Resin solebars present their exterior faces away from supports, with a further 25-degree inclination. End structures present their exterior faces upwards and incline 25 degrees. Deck combs incline 25 degrees about X, leaving the perforated cap faces away from proposed support contact.

Resin plates use a nominal 200 × 125 × 235 mm geometric envelope, 5 mm XY borders, 5 mm gaps, a 5 mm base offset, and a 5 mm upper margin. The base offset reserves space; it is not an actual raft or support structure. FDM plates use the nominal 256 mm cube, 5 mm borders and gaps, and reserve the entire front band Y < 30 mm for the X1C cutter/exclusion risk. This reservation does not claim a measured configured build exclusion polygon. Additional plates are created as required.

These are geometry-only layouts. They contain no vendor printer profile, material profile, supports, rafts, exposure schedule, layer settings or prepared slicing. Actual supports, islands, drainage, suction risk, material settings and vendor slicer import remain NOT RUN until checked in the selected manufacturing workflow. Printed and cured fits also remain NOT RUN.

## Independent actual-file readback

The verifier reads the files written to the final project directory. It checks native-file identity, STEP solid count, solid validity, bounds and volume; STL connectivity, watertightness, face winding, degeneracy, duplicated faces, finite coordinates, bounds and volume; and 3MF ZIP integrity, XML, units, indexed vertex/face identity, placement matrices, quantities, envelope clearance and spacing.

The default verifier command runs component STEP/STL plus native target measurement, a memory-bounded assembled STEP stage, then streaming 3MF. The assembly extractor reads the actual assembled STEP once, measures its entire compound and exports every readback solid to an unmodified BREP file. It then exits. A fresh process validates each exact extracted solid and compares its topology counts, bounds and volume with the extraction record. No native document or whole-assembly validity workspace remains resident during a solid check. Every actual assembly solid receives its own validity call; there is no validity reuse in that stage. A recursive container check ensures that the compound contains only the accounted-for solid leaves, with no unexamined loose faces or edges.

The parts stage first verifies each source and assembled-occurrence target against the actual saved native document. Its checker bytes are preserved exactly as `source/verify_exports_core.py`; the wrapper `source/verify_exports.py` has a separately recorded source hash. Existing component checkpoints may only resume when their core, native, export-manifest, runtime and actual export-file hashes match. A changed native master, including the headstock correction, requires a fresh matching parts check. The assembly extraction and each isolated validity result additionally bind to the wrapper hash, actual assembly STEP hash, extraction-manifest hash and individual BREP hash.

Atomic checkpoints under `records/export_checkpoints/` retain each completed component, isolated assembly-solid and 3MF check. The `assembly_solids/` directory contains verification readback intermediates, not new construction masters or print instructions. Only complete checks whose delivered and extracted file hashes still match can resume; partial assembly progress is not promoted to a completed STEP result. A combined `export_verification.json` appears only after every stage completes and the actual files are rechecked against the saved results. To run or resume a single stage:

```bash
/usr/bin/python3 source/verify_exports.py --root . --stage parts
/usr/bin/python3 source/verify_exports.py --root . --stage assembly
/usr/bin/python3 source/verify_exports.py --root . --stage 3mf
/usr/bin/python3 source/verify_exports.py --root . --stage combine
```

The first single-process full verification attempt terminated with exit code 137 while reading the assembly, before it saved a combined result. No geometric FAIL was reported before that resource interruption. Its stdout-only component passes are discarded as acceptance evidence. A fresh component stage produced a saved checkpoint, but keeping the whole assembly resident during subsequent validity checks also ended with a process kill. Exit code 137 identifies the kill, not its exact kernel cause; no kernel OOM diagnostic was retained. The extraction/isolated-solid method resolves that remaining memory coupling. Those interrupted attempts do not establish geometric failure or completed assembly acceptance. No geometry file is repaired by the verifier. The separate headstock engineering correction changes the final native/export identities and is not a mesh-repair response to these resource interruptions.

STEP volume tolerance is the greater of 0.0001 mm³ and one part per million of the native volume; bound tolerance is 0.001 mm. Mesh volume tolerance is 0.5%; bound tolerance is the stated tessellation deflection plus 0.00005 mm. These are digital comparison tolerances, not manufacturing fit allowances.

Repeated, translated planar mesh-sheet STEP solids can reuse an earlier validity result only after a complete face/wire/edge fingerprint agrees at 0.0000001 mm, including outer-wire identity and face orientation. Curved solids receive their own validity checks. This avoids repeating the expensive lattice validity operation for identical copies while still reading and comparing every delivered geometry.

FreeCAD 1.0's mesh intersection routine can flag near circular cap boundaries even when the triangles are disjoint. The verifier preserves its raw finding and audits every reported triangle pair using double-precision separating planes. A positive gap greater than 0.000000001 mm proves that pair disjoint. Contact confined to a shared indexed manifold edge or vertex is allowed within 0.0000001 mm. Any remaining pair fails verification and retains its indices for examination. This review does not move or repair mesh geometry.

The isolated pipeline test found 164 raw near-contact reports across two deck coupons. Every reported pair had a separating plane: the minimum measured gaps were 0.000418324 mm and 0.000474953 mm. The same test passed four STEP readbacks, three connected watertight print meshes, five geometry-only 3MF readbacks and layout quantities of two, one and three. Synthetic intersecting and overlapping triangle cases remained classified as intersecting. This test establishes the pipeline behaviour; the delivered model's separate final `export_verification.json` is the authority for the actual delivered files.

All export console warnings require an explicit investigation. The final export generation report records them. The verifier rejects unresolved warnings. Physical printing, painting, assembly and track running are outside these digital checks and remain NOT RUN unless separate physical evidence records them.

## Final dd1 production verification

The final delivered master has SHA-256 `dd1ba7d49fc42bbd40e1fe0bda1c61d8c1cb1662269263206383cc319cba8995`. Its fresh actual-file report, `records/export_verification.json`, is PASS: 109 STEP files (108 definitions and one assembled file), 83 printable STL files, 86 geometry-only 3MF files (83 parts and three numbered layouts), and 83 layout quantity checks. Generation emitted no console warnings and preserved the native file. The separate readback again confirms the master remains unchanged. Vendor slicer import, physical manufacture, fit and running remain NOT RUN.

The final 83 print meshes contain 3,553,866 triangles. 20 meshes raised raw FreeCAD intersection flags. The independent audit examined every one of their 1,906 unique reported pairs: all 1,906 have a separating plane, no indexed-adjacency exemption was needed, and no pair remains unresolved. The smallest proven separation is 0.000021578032 mm. No vertex, triangle or native face was moved, removed, filled or repaired. The maximum print-mesh volume difference is 0.048580198%, against the declared 0.5% comparison tolerance. The per-file raw findings and numerical audit remain in the final report; these production results supersede the earlier coupon-only and superseded-model examples as acceptance evidence.

The actual assembled STEP was read once and all 125 solid leaves were exported, unhealed, as hash-bound BREP intermediates. All 125 actual solids then passed separate fresh-process validity checks. The extraction/isolated-solid stage completed PASS, including compound structure, total volume, bounds and source preservation. The largest STEP volume difference is 0.002077210629 mm³ within its per-file absolute/relative tolerance; the largest world-bound difference is 6.5767835622e-11 mm.

A further read-only check, `source/verify_assembly_occurrences.py`, matches all 125 actual solid metrics to all 125 native-validated occurrences using volume and all six world bounds. `records/assembly_occurrence_readback.json` is PASS, with no unmatched occurrence and no multiple metric candidates. Its maximum matched volume difference is 2.59811522056e-05 mm³; the maximum matched world-bound difference is 6.5767835622e-11 mm. The tolerances are 0.001 mm per world bound and the greater of 0.0001 mm³ or one part per million for volume. This establishes complete metric correspondence, not an independent exact surface-identity proof. It retains the completed actual-solid validity and extraction bindings without reopening CAD or changing the core checker.

Re-run the additional occurrence gate after a complete export readback:

```bash
/usr/bin/python3 source/verify_assembly_occurrences.py --root .
```

Final generation took 706.83 seconds including its wrapper; final readback took 460.09 seconds including fresh-process startup. The sum of reported verification stages is 429.65 seconds. The readback wrapper sampled a peak process-tree RSS of 2,436,096 KiB and the kernel reported a maximum child RSS of 2,296,320 KiB. Tree RSS may count shared pages more than once and is not a portable memory limit. Final export generation, the remaining rendering, and export readback ran in separate heavy-work windows. The actual raw resource records are in `records/resource_measurements/`; the regeneration resource annotation explains its earlier incomplete descendant sampler rather than presenting that low figure as a CAD memory requirement.

Superseded unbound acceptance aggregates and export checkpoints were moved to a private, hash-checked archive before this final run. `records/superseded_records_archive.json` records that housekeeping. The separate 2114-to-dd1 curve amendment remains intentional verification evidence and was not removed. The saved `verify_exports_core.py` bytes and the assembly extension's independent hash identify the actual methods used for this final readback.
