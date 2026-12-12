VGA diagnostic slicing runner

Prepared from the actual Class 47 R02 slice_part.py workflow. This is an actual
PrusaSlicer CLI diagnostic of the supplied final export meshes, not a substitute
for selecting the X1C machine profile in Bambu Studio before printing.

Requirements: Python 3.11+, numpy, matplotlib; PrusaSlicer 2.9.2 CLI.
Install a suitable PrusaSlicer executable for your system, then supply its path
with --slicer. Slicer runtime binaries are not bundled with this project.

From a delivered project root containing parts_manifest.json:
python3 source/slice_vga.py --manifest parts_manifest.json --root . \
  --out validation/slicing --slicer /path/to/prusa-slicer

Select representative parts by their manifest names using --parts NAME NAME.
Manifest schema: {"parts":[{"name":"Panel_Left_A","print_stl":"exports/print/Panel_Left_A.stl"}],"fit_coupons":[]}.
The manifest may instead be a list. Each row can optionally override
slice_support_mode as none, buildplate or all. Relative paths use --root or the
manifest parent. Explicit STL paths or an exports directory also work.

Profile: 256 x 256 x 256 mm volume, 0.2 mm nozzle, 0.08 mm first/model layers,
0.22 mm extrusion, 3 walls, Arachne, 15% rectilinear infill, 4 solid layers,
5 mm brim, automatic supports on all surfaces, generic PLA 205 C and bed 60 C.
The final R02 detail profile uses a 70% nozzle-based minimum bead width
(0.140 mm), 25% minimum feature size (0.050 mm), 0.005 mm slice-closing radius,
zero input simplification and 0.001 mm requested G-code path resolution.
These settings keep the two runner contour peaks distinct and retain an open
link window in the actual layer paths. The initial 85%/default-closing profile
comparison is preserved under validation/slice_profile_comparison. These are
digital path observations; calibration, paint and physical survival still need
the supplied detail coupon and a print trial.
No dimensional compensation or automatic mesh rescaling is requested.
The matching standalone ini is VGA_X1C_02_PLA_diagnostic.ini.
No Bambu machine start/end G-code or hardware qualification is claimed.

Per part: unchanged STL hash, model information, slicer log, actual layer count,
extrusion bounds, model-layer continuity, 0.08 mm first-layer check, input/brim
bed-fit check, and manifold check. Actionable log messages remain visible.
The parser rejects arc G-code rather than silently omitting it.

Six actual model layers are selected by height fraction for toolpath preview.
Use --preview-z 1.2 3.4 to add particular print-Z sections. The nearest actual
model layer is used and recorded. Preview images and compressed path caches
come from the produced G-code. Preview line widths are illustrative; path
coordinates are real millimetres. They still require visual review.

Diagnostic G-code is hashed, analysed and removed by default. --keep-gcode
retains it temporarily for deeper inspection. Do not package or print it.
--reuse-gcode allows analysis only if both original STL and profile hashes agree.

Delivered VGA evidence is in validation/slicing/: slicing_summary.json records
the set of runs; each part directory contains slice_report.json, model_info.log,
slicing.log, diagnostic_profile.ini, layer_preview_manifest.json and actual
G-code-derived previews/path caches. The report records the exact input STL
hash, slicer version and profile hash. A report only applies to that exact mesh
and profile. Re-run the changed parts after editing/exporting the model.

The reports distinguish processing success from real print quality. Inspect
the preview images and your own Bambu Studio layer view around panel bends,
small ribs, unsupported fittings, bearing seats and coupling sockets. Use the
native PrintNote and exported orientation for each part. The final guide lists
any remaining warnings or unqualified checks; no physical print result is claimed.

Recreate the critical-feature contact sheet
------------------------------------------
The included previews and path caches are ready to inspect. To regenerate the
critical-feature sheet after an export, first run slice_vga.py for all parts
with --keep-gcode, using the command above. Then run:

  python3 source/review_slicing.py

This reads the retained diagnostic G-code to add specific bearing, socket,
roof-key, panel-foot and buffer-head layers. It rejects stale STL hashes before
aggregating the reports. Remove the diagnostic G-code after reviewing it; the
release disposal record retains its hashes. It is not printer-ready X1C code.
After the required views are reviewed, run source/discard_diagnostic_gcode.py.
It checks each generated file against its recorded hash before removal and
writes per-part and aggregate disposal records. The retained profiles, logs,
metrics, path caches and images remain available.

For the new R02 details, locate feature review windows from the saved native
geometry and the manifest's exact print rotations/translations, then plot the
nearest actual model layers. The first command uses FreeCAD's Python:

  python3 source/locate_detail_slice_targets.py --root .
  python3 source/review_detail_slicing.py --root . \
    --targets validation/r02_detail_slice_targets.json

These views include enlarged rib heads, narrow runner edges, the curved centre
seal, end channels, leaf relief, suspension links, keeper and lowered lever
root. Exact input hashes are checked. The images need visual review; successful
processing does not prove that paint, support removal or real printing will
retain every small feature.

R02 finer-detail review
----------------------
review_detail_slicing.py also plots actual layers through the new paired heads,
runner edges, curved seal, end T-section, spring/link relief and handbrake.
Its targets come from native feature positions transformed into the final
print frame. The resulting preview is previews/r02_slicing_details.png and
its exact mesh/G-code identities are recorded in validation/slicing/.
The companion native-derived target JSON supplies the required --targets file.
