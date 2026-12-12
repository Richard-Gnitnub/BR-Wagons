VGA R03 — geometric resin-candidate diagnostics
==============================================

The supplied checks inspect the delivered meshes. They do not create or
validate a Formlabs printer job. PreForm was unavailable in the construction
runtime. No exposure, support tree, resin compensation or Formlabs machine
profile has been invented to substitute for that missing process validation.

What is checked
---------------
1. FreeCAD explicitly meshes every printable native solid explicitly. Standard
   exports request absolute 0.01 mm / 5 degrees; buffers, suspension and the bore
   coupon request finer 0.005 mm / 2 degrees. Angular values are converted with
   math.radians(). Relative=False. These are requested tolerances; maximum
   surface deviation has not been measured. The actual per-component settings are in parts_manifest.json; a bounded
   resource-driven policy decision is recorded in validation/meshing_policy.json.
   Native display settings remain
   0.01 percent View Deviation and 5 degrees, which are separate quantities.
2. export_model.py reimports each actual STL and STEP. Geometry-only 3MF
   packages use the delivered STL coordinates and faces exactly. Their build
   placements are checked independently against a 200 x 125 x 235 mm envelope,
   5 mm lateral support-placement reserve per part, 2 mm bed-edge margin,
   2 mm separation between reserves, 6 mm model elevation and 2 mm top margin.
   Those reserves are planning allowances, not generated support footprints.
3. review_resin_geometry.py reads the exact STL bytes without mesh repair or
   retessellation. It intersects every printable part at plane centres spaced
   0.05 mm in print Z. The first plane is 0.0250001 mm; a 0.0000001 mm offset
   avoids exact vertex ties. Every intersecting boundary endpoint must have
   degree two after nine-decimal-place coordinate comparison, and each
   nonempty section must have positive signed material area. This numerical
   closure comparison is not a measured manufacturing accuracy.
4. locate_resin_section_targets.py reads named native features and transforms
   their bounds with the exact export rotation and translation. The geometric
   reviewer samples those regions on a nominal 0.035 mm XY grid at four phases:
   (0,0), (0.5,0), (0,0.5), (0.5,0.5) pixels. Black indicates occupied point
   samples and blue shows the exact section contour. Occupied area includes
   surrounding material; it does not isolate a feature's strength or prove
   that a small feature will print. Pixel pitch is not dimensional accuracy.
5. check_3mf_import.py actually opens each current 3MF in PrusaSlicer with
   --info. It checks object/facet counts and manifold reports. This is an
   independent application-import check, not a PreForm import or an SLA slice.

Reproduction
------------
Run from the project directory. Commands involving FreeCAD require its Python
environment; on the tested Linux system that was /usr/bin/python3 with modules
at /usr/lib/freecad/lib. The diagnostic plotting command requires NumPy and
Matplotlib (tested using the separate Python 3.12 plotting runtime). The
construction helpers are not imported by these read-only inspections.

  python3 source/export_model.py --model CAD/VGA_Native_R03.FCStd --root .
  python3 source/locate_resin_section_targets.py --root .
  python3 source/check_resin_section_algorithm.py --root .
  python3 source/review_resin_geometry.py --root .
  python3 source/check_3mf_import.py --root . --slicer /path/to/prusa-slicer
  python3 source/check_release.py --root .

The last gate also requires the native validation, saved display, viewport,
R02 interface-preservation and fresh-reopen reports. It never rebuilds, saves
or repairs the model. Report hashes must match the exact delivered files.

Outputs and interpretation
--------------------------
validation/resin_geometry/resin_geometry_summary.json gives the scope,
settings, exact input hashes, section counts, target windows and results.
Each printable component has all_sections.csv and a maximum-area section
preview. targets/ contains four-phase detail views. rib_head_grid_phases.png
is a wide view for the illustrated guide. The six analytical square/ring
algorithm checks are recorded separately; they are not printer calibration.

Closed sections alone do not prove physical printability. The diagnostic
omits anti-aliasing, exposure, optical spread, resin flow, cure, shrinkage,
peel forces, unsupported islands, support scars, paint and post-processing.
Inspect candidate orientations, access, cups, supports and all layers in the
actual selected Form Studio 1 resin profile in PreForm before a physical job.
Use the comparison and fit coupons with the same material, layer profile,
orientation, wash, cure and paint as the intended wagon. Record those results
before reducing retained structural walls or committing running interfaces.
