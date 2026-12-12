HAA R02 EXPORT AND RENDER UTILITIES

Validation/export command
  /usr/bin/python3 verify_exports.py MASTER.FCStd --manifest components.json --out OUTPUT --prefix HAA_R02 --explode-factor-property Parameters.ExplodeGap

The manifest is a JSON list, or an object with a components list:
  [{"name":"HopperBody","print":true,"color":[0.65,0.68,0.72],
    "explode":[0,0,18]}]
name is the internal FreeCAD object Name, not its Label. Each physical part
must have one source entry. label and filename are optional. Colours are RGB
fractions. explode is a presentation offset in millimetres.
For the HAA master, source components.json stores explosion factors instead.
Pass --explode-factor-property Parameters.ExplodeGap to multiply these by
the saved native control. The resulting export_manifest.json contains actual
millimetre offsets and retains the original factors and control value.
print:false excludes the object from manufacturing outputs. Set preview:true
to export its mesh separately under preview_reference for labelled reference
visualisation. No source FCStd is overwritten.

Outputs
  STL/: one actual STL per physical source, at native assembly coordinates.
  HAA_R02_Assembly.step: physical definitions only; no display links.
  HAA_R02_Geometry_Assembly.3mf: geometry-only assembly, one item per source.
  export_validation.json: complete native, STL, STEP and 3MF checks.
  export_manifest.json: actual exported paths, colours and geometry metrics.

Print import
STL does not encode units. Import in millimetres at 100% scale. All physical
files retain the wagon's assembled coordinates, so individual parts can sit
above or away from the build origin until positioned in PreForm. The 3MF
declares millimetres and retains the assembled arrangement; it is not a
packed or supported print plate. Separate, orient and support the intended
physical parts before slicing. Only STL/ contains the 21 final wagon parts.
The two wheelset meshes in preview_reference/ are bought-hardware envelopes,
not printable wheelsets. The coupon files form a separate test print.

Native documents are reopened and recomputed. The utility checks valid single
solids, object error states, actual STL closure/connectivity/orientation,
STEP reimport solid count/bounds/volume and actual native multi-object 3MF
reimport. It also checks the 3MF XML units, object count and build item count.
STEP comparison uses check_step_roundtrip.py, which must stay beside the
export utility. It associates solids by centroid and uses optimal BRep bounds
without triangulation or shape tolerances, avoiding conservative control-pole
bounds on trimmed surfaces. Per-component volume tolerance is 0.01 percent
(absolute floor 0.00001 mm3), gated by valid solids, matching optimal bounds,
centroid agreement and bidirectional boundary samples below 0.005 mm. Actual R02 sample counts, errors and results are recorded in
export_validation.json. They are not copied from the previous release. Small
mass-integration differences are accepted only within the declared tolerance
and alongside valid solids, matching bounds and sampled surfaces.
The deterministic sampling covers all faces for components with 64 or fewer
faces; otherwise it uses the largest 32 faces by area and 32 evenly distributed
face indices, removing duplicates. Each selected face supplies a trim-checked
five-point UV grid and up to four edge midpoints, measured to matched faces in
both directions. This is sampled coverage, not a global Hausdorff-error proof.
Mesh volume uses compensated double-precision tetrahedral summation because
FreeCAD Mesh.Volume can accumulate noticeable floating-point drift on dense
meshes. Both values are retained in the record.
Representative native edit/restore/link checks belong in the R02 validator
record and edit specification. PreForm slicing and physical checks are marked NOT RUN.
Exit codes: 0 PASS, 2 completed with recorded validation failures, 3 exception.

Rendering command
  blender -b -t 4 -P render_exports_blender.py -- --manifest OUTPUT/export_manifest.json --out OUTPUT/previews --prefix HAA_R02 --views assembled,side,end,underside,exploded --samples 64 --engine BLENDER_WORKBENCH

Blender 4.x imports only the actual exported STL meshes. The default engine is CPU Cycles; the R02 release uses Blender Workbench
studio lighting and cavity emphasis so fine geometry remains legible.
The release images are 1800 x 1080 pixels. Shading is presentation only. It does not repair, smooth or generate
replacement model geometry. A scene scale factor changes presentation units
only. Add --include-reference only when intentionally displaying and labelling
the exported non-print references. Their inclusion is recorded.
Exploded rendering requires explicit explode offsets in at least one entry;
without those, that view is recorded NOT RUN. Use --width and --height to
change image size. The render_record.json states the included files and views.
The previews are CAD geometry illustrations, not photographs, slicer outputs
or evidence of a successful physical print.

Environment tested
FreeCAD 1.0.0, Open CASCADE 7.8.1, Python 3.13.5; Blender 4.3.2 Workbench (release previews) and CPU Cycles.
The exporter was exercised with the two-part resin coupon through all three
file formats. The renderer was exercised and visually checked on that output.
