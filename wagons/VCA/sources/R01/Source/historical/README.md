# British Rail VCA R01 - OO 1:76.2

This is a separate VCA project built to the BR 3D Modelling Reference Pack R01 core requirements and Fine-Detail Railway Models profile. The recovered VBB R02 and VDA R01 models remain unchanged.

## Open first

- `VCA_R01.FCStd` - editable native FreeCAD master.
- `reports/VCA_R01_Engineering_Guide.pdf` - illustrated construction, assembly, manufacturing, evidence and verification guide.
- `views/VCA_R01_Preview.png` - assembled and exploded overview of the actual exported geometry.
- `livery/VCA_R01_Livery_Placement.pdf` - qualified A4 landscape paint/lettering placement study.
- `records/release_verification.json` - release summary and explicit incomplete checks.

## Subject and livery boundary

The production specification is BR VC010D issue 2, lot 3832, batch 200450-200549. Wagon 200480 provides the principal detailed photographic reference: Hugh Llewelyn's photograph at York on 15 September 2010. The image shows a departmental/preserved survivor with faded ADC lettering. The model reconstructs standard production geometry; it does not reproduce every alteration, faded marking or damaged feature of that 2010 survivor.

Literal **Speedlink markings are NOT SUBSTANTIATED**. The photograph supports a BR double-arrow with Railfreight wording, red upper sides/plain ends, grey lower sides and a dark roof. Earlier revenue-service date, number/data treatment and repaint date remain unresolved. The clean finish is an evidence-qualified Railfreight study, with the disputed revenue data area blank. It is not a verified dated revenue-service replica of 200480.

Original BR dimensions take priority over photographic estimates and commercial descriptions. The records distinguish documented dimensions, photo estimates, inferred geometry and manufacturing adjustments. No door-mechanism works drawing or complete selected-wagon reverse/end set was recovered. Exact small fitting counts/types and hidden pipe routing remain qualified.

The underframe includes representative reservoir/cylinder geometry and a main air pipe. Complete distribution pipework, valves and brake-linkage routing remain unresolved and are not reproduced as a complete system.

## What to print

There are **25 vehicle parts: 20 resin and five FDM**, plus **four coupons**. The two door leaves on each side are modelled closed within the one-piece body shell. Working sliding doors are not provided.

Use the individual STLs under `exports/resin/` and `exports/fdm/`. Their minimum Z is zero; the floor and bearing carriers have recorded manufacturing rotations. Resin orientation and supports still need to be prepared in the actual slicer.

The files at the top of `exports/` ending `_assembly.stl` retain assembly coordinates for inspection/rendering. They are not separate extra parts. Objects named `REFERENCE` and `bought_envelope` represent bought wire, couplings, wheels or axles; do not print them as working hardware. The STEP file contains the 25 physical vehicle solids, excluding coupons and bought-component references.

The three 3MF files in `exports/3mf/` are **GEOMETRY ONLY**:

- `VCA_R01_Resin_Shells.3mf`: body and roof.
- `VCA_R01_Resin_Details.3mf`: separate resin details and resin coupons.
- `VCA_R01_FDM_Trial_Layout.3mf`: floor, four bearing carriers and bearing coupon.

They contain no supports, printer/material profile, exposure data, filament settings or toolpaths. They are inspection layouts, not approved print jobs.

## Manufacturing and assembly

The intended visible-detail machine is the **Formlabs Form Studio 1**, verified as a real product with a nominal 200 x 125 x 235 mm build volume and 35 micrometre XY pixels. Pixel size is not a qualified minimum feature. Alpha Model Resin V1 at 50 micrometre layers is a proposal; the actual resin is not confirmed. The FDM proposal uses the Bambu Lab X1C with unfilled PLA, a 0.4 mm nozzle and 0.12 mm layers for hidden structure. The installed nozzle/material have not been newly verified.

Print the bearing coupon, paired actual roof/body sections and detail coupon first. Also trial one actual disc-brake pack and suspension unit: the cosmetic disc annuli are 0.20 mm thick and are not qualified by the general wall coupon. Measure the actual wheelsets, bearing cones, nuts and screws before approving their fits. No global shrink compensation is applied.

The nominal wheel envelope is 12.5 mm tread diameter with a 26 mm pinpoint axle and 2 mm shaft. The BR wheel diameter scales to 12.4934 mm. Bearing seats retain the VBB trial 2.15 mm bore, 2.8 mm depth and 3.2 x 0.4 mm flange recess. These are unmeasured hardware provisions, not a supplier-fit guarantee.

Four M1.6 screws attach the body/floor from below into captive nuts. Four separate M1.6 screws attach the bearing carriers from above. Keep the roof and brake packs removable. Remove each brake pack before lowering its wheelset and carriers; do not flex the cosmetic suspension to force an axle out. See the guide and `records/assembly_and_manufacturing.md` for the complete sequence and bought-in list.

## Native construction and editing

Tested runtime: FreeCAD 1.0.0 on Linux. The native document contains stock FreeCAD sketches, features and expressions, with no custom Python proxy or external model link. It can reopen and recompute without the builder.

`Parameters` holds named controls. Model units are millimetres; X is longitudinal, Y transverse and Z above railhead. `Side L` is negative Y; `End A` is negative X. The `Scale` field records the job scale and is not a global rescale control. Use ordinary recompute after editing the relevant dimension. Large changes can require redesign of the fixed detail topology; the supplied verification record states the measured test ranges.

The dense native fixing fields make recomputes relatively expensive. A body correction took about 197 seconds in the verification environment, and spreadsheet edits can trigger a broad recompute. Allow it to finish before making another edit. Use group visibility to switch between the already-defined assembled and exploded arrangements without editing parameters.

`Assembled` and `Exploded` contain App::Link instances of the same component definitions. `Explode` changes presentation only. Hide one arrangement before showing the other. Export source definitions, never exploded display positions.

Saved display: 0.01% View Deviation and 5-degree Angular Deflection. Standard mesh: 0.01 mm absolute linear deflection, 5 degrees. Roof and convex buffer components use 0.005 mm and 2 degrees. Relative deviation is disabled; scripts explicitly convert degrees to radians. These are meshing targets, not measured maximum surface-error or printer-accuracy claims.

## Reproduce in a separate folder

The existing files are the editable master. Rebuild into a separate folder to preserve them. With the supplied Linux FreeCAD Python environment available:

```bash
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vca.py --output-dir /absolute/path/VCA_R01_rebuild
```

Copy the `source/` directory into that new folder before running the following commands from the rebuilt folder. Keep the original `records/source_record.json`, livery evidence and guide source with it if regenerating the complete report.

```bash
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py VCA_R01.FCStd --evidence records/view_configuration.json
python3 source/make_layouts.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vca.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vca_exports.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/check_mesh_self_intersections.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/diagnose_mesh_self_intersections.py
python3 source/render_vca.py
```

The first self-intersection stage retains raw FreeCAD candidate flags and can return a non-zero status. Run the exact-classification stage next even when those candidate flags occur; inspect its combined result and sanity controls. Do not treat an API warning as a confirmed crossing or suppress a genuine failed/unperformed check. The two stages retain their evidence separately within the resulting report.

These commands reproduce geometry and automated checks. A new build needs its own saved-native donor binding, native GUI/reference review and recorded scope before its final release record is regenerated. Do not copy the old master hash into new results. Once those records genuinely describe the current file, `python3 source/make_release_record.py` and `python3 source/make_guide.py` regenerate the release summary and guide. The guide generator rejects a release record belonging to a different native file.

`source/export_vca.py` re-exports meshes and STEP from the saved native definitions without editing the master, and refreshes the manifest's current bounds, volumes and print translations. The shared mesh policy matches `build_vca.py`. Regenerate exports after any geometry change. On another operating system or FreeCAD installation, adapt the Linux import path to that installation's FreeCAD Python environment. Ordinary native editing does not require these external Python packages.

Renders require Python 3, NumPy, Pillow and a C++17 compiler. The PDF generator requires ReportLab, PyMuPDF and pypdf. The model source uses only stock FreeCAD modules.

## Verification and incomplete checks

Read `records/release_verification.json` for the exact final result and its bound file digests. The independent native checker covers geometry, dimensions, saved reopen/recompute, links, selected parameter changes, restoration, fit/envelopes and installation paths. The independent export checker reopens the actual STEP, STL and geometry-only 3MF files.

Earlier diagnostic records are retained separately. They document the 0.03 mm lower-runner/headstock clash and its native correction; they do not describe the corrected release state. The mesh-intersection records also retain the raw FreeCAD candidate flags alongside exact triangle-pair classification, so numerical warning flags are not silently converted into a pass.

CPU mesh renders provide actual-geometry visual evidence. The offscreen configuration process could not create an OpenGL context, so its report correctly records no GUI inspection. A separate **actual desktop inspection in FreeCAD 1.0.0 succeeded**: the saved model opened without the builder, both sides/ends, roof, underside and enlarged door mechanisms displayed, and the existing exploded arrangement was inspected. The document was closed with Discard and its master hash stayed unchanged. See `records/gui_inspection.json` for the exact scope and screenshot availability. CAD view colours are simplified; use the livery sheet and qualified colour study for paint guidance. CPU renders remain labelled separately from genuine GUI evidence.

**PreForm slicing, Bambu Studio slicing, physical printing, washing/cure results, cured fit, bearing fit, wheelset installation on the bench, rolling and layout running are NOT RUN.** This pack is a digitally checked engineering model with explicit prototype and manufacturing qualifications, not a physically proven vehicle.

## Evidence, licensing and integrity

`records/` includes the source register, 23-item feature inventory, photo traces and homography, original-dimension transcription, reuse decisions, saved-native donor comparisons, manufacturing basis and independent checks. `reports/` contains component and parameter CSVs. `standard/` contains the recovered R01 standard/profile.

The Hugh Llewelyn photograph and derivatives retain CC BY-SA 2.0 attribution and licence in `records/photo_trace/ATTRIBUTION_AND_LICENCE.txt`. External BR diagram books and other references are linked rather than redistributed as complete books. The photograph's caption errors and the build-date/earlier-diagram conflicts remain recorded.

`SHA256SUMS.txt` covers all delivered files except itself. The downloadable ZIP has a separate checksum. Recovered donor and reference-pack input files are checked against their initial hashes; they were not overwritten or included as altered VCA components.
