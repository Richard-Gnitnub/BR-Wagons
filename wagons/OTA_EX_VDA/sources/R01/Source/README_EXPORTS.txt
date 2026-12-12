OTA EX-VDA R01 — EXCHANGE EXPORT AND READBACK

Run only after the final native CAD and verification/build_manifest.json agree:

    /usr/bin/python3 source/export_ota.py --reference-step

Use the interpreter matched to the installed FreeCAD library. The tested project
environment provides the modules in /usr/lib/freecad-python3/lib; the script also
checks common alternative Linux paths. The script uses FreeCAD Part, Mesh and
MeshPart plus the Python standard library. It does not need trimesh, a custom
FreeCAD Python proxy, a slicer or a network service.

To repeat actual-file inspection without regenerating the exports:

    /usr/bin/python3 source/export_ota.py --phase verify

--root-dir selects a separate regenerated project. --cad and --manifest override
the default native master and build-manifest paths. --phase export is available,
but intentionally leaves the full delivery readback status NOT RUN until the
verify phase is completed. Export and verification never save the native FCStd
or modify the build manifest; input hashes are checked at completion.

OUTPUTS
exports/step/parts: individual printable parts, including coupons and load trays,
in the native assembled coordinate system.
exports/step/OTA_ExVDA_R01_Empty_Assembly.step: printed vehicle components only.
The optional separately named hardware reference STEP is DO NOT PRINT.
exports/stl/resin and exports/stl/fdm: individual print-oriented files, minimum
X, Y and Z set to zero. No print supports or rafts are generated.
exports/assembled_mesh: source-coordinate meshes for all printed parts and
explicitly labelled bought hardware and representative timber references.
exports/assembled_mesh/render_manifest.json: source object, process, explode
offset, coupon/option/reference flags and relative mesh path for each component.
exports/3mf: standard geometry-only multi-object layout files.
exports/export_manifest.json: native-to-export provenance and recorded settings.
verification/export_readback.json: actual-file readback measurements and status.
verification/print_orientations.csv: orientation and support-planning proposals.

MESH TARGETS AND LIMITS
Resin: 0.005 mm absolute linear deflection and 2 degrees, converted explicitly to
radians. FDM/reference: 0.01 mm absolute and 5 degrees. Relative=False throughout.
The requested deflection is a meshing target, not an independently established
maximum surface-error bound or a statement of printer accuracy.

STL units are not encoded by the format. Numeric coordinates use millimetres;
the actual readback bounds and volumes are compared with the native source.
Every printable part must be one valid native solid and one closed, correctly
oriented mesh component. No mesh-repair operation is present in this pipeline.

LAYOUTS
Resin envelope: 200 x 125 x 235 mm. FDM envelope: 256 x 256 x 256 mm.
Resin reserves 10 mm at each bed edge and at least 20 mm TOTAL between part
bounding boxes, allowing 10 mm PER SIDE for a later support footprint. FDM
reserves 5 mm at each edge and at least 5 mm TOTAL between part bounding boxes.
Resin height checks reserve a further 6 mm for a later support lift; no support
geometry is included. These are planning allowances, not actual support designs.
The deterministic layout may use several plates. A separate build transform
places each actual STL mesh; XML and native-reader readback verify those
transforms, object separation, size, volume and triangle counts.

These 3MFs are GEOMETRY ONLY. They contain no supports, exposure, material,
machine profile, layer settings or toolpaths and are not prepared slicer jobs.
Actual support design, washing, curing, fit and physical manufacture are NOT RUN.

ACCEPTANCE
Individual STEP and assembly STEP are read with Part.read and checked for valid
solid count, bounds and native-volume agreement. STEP bounds tolerance is
0.001 mm; each solid's volume tolerance is max(0.001 mm^3, 0.001%).
STLs are reopened with Mesh.Mesh. Closedness, components, manifoldness, winding,
corrupted facets, signed volume, facets and bounds are recorded. Required volume
error is below 0.5%; required bounding-coordinate error is below 0.02 mm.
Actual 3MF ZIP/XML is parsed independently, then FreeCAD's Mesh reader reopens
the file where supported. XML coordinates and triangles must agree with actual
STL readback. Any bad mesh is FAIL. A genuinely unsupported 3MF reader is NOT RUN,
with XML results retained separately; it is never described as a successful
native-reader check. Reference geometry remains DO NOT PRINT even when its mesh
integrity passes.
