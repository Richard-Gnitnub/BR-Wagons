BR 3D MODELS — VDA 210283 — R01
OO 1:76.2 | Railfreight red and grey | Bridgend, 1 December 1988

START HERE

Open documentation/VDA_R01_Construction_Guide.pdf, then VDA_R01.FCStd.
The HTML guide contains the same content and can be edited or printed.

This is a digitally checked construction candidate. Physical printing, cured
fit, bearing fit, wheel back-to-back/flange measurement, coupling tests and
running trials have NOT been performed. PreForm support/layer review and a
Bambu Studio machine job also remain outstanding. Start with the four coupons.
The final evidence/verification_summary.json records the checks actually run.

SUBJECT AND STANDARD

Standard production VDA, number 210283, VD001A, lot 3908, Shildon batch
210100–210399. LTSV records 1977; the individual build day is unknown. Gavin
Judd's photograph supplies the selected side and 1 December 1988 condition.
Original BR VD001A Issue 3 supplies principal dimensions and equipment types.
The opposite side and both complete ends of this particular wagon remain
unavailable; same-design 200955 photographs support declared type inferences.

BR 3D Modelling Reference Pack R01 governs construction and verification.
The applicable profile is its Fine-Detail Railway Models profile, adapted to
visible resin components and functional X1C FDM parts. Copies of the standard
and profile are in documentation/. VBB R02 is preserved; no donor file changed.

DELIVERED FILES

VDA_R01.FCStd
  Native FreeCAD master: Parameters, native feature history, component
  definitions, linked Assembled and Exploded arrangements, separate coupons
  and labelled bought/formed reference envelopes. No custom Python proxy.

exports/VDA_R01_Assembly.step
  25 printed vehicle parts in assembled coordinates. Excludes coupons,
  exploded copies and bought/formed reference envelopes.

exports/resin/ and exports/fdm/
  29 individual printable STL files: 25 vehicle parts plus four trial coupons.
  Each is centred in X/Y and placed at minimum Z=0. Floor and bearing blocks
  have explicit FDM print rotations. Resin orientation/support design remains
  a slicer decision. No automatic resin supports have been invented.

exports/3mf/
  Resin shells, resin details/coupons and FDM trial layouts. Geometry only:
  no exposure settings, supports, slicing profile or machine toolpaths.

exports/*_assembly.stl and exports/bought_envelope_*.stl
  Assembly-position meshes used by the reproducible renderer. These are NOT
  the individual print set. Use the resin/ and fdm/ subdirectories for printing.

previews/
  Assembled, exploded, both sides, both ends, roof, underframe, underside and
  detail views. They depict the actual exported meshes. Paint and lettering
  are flat appearance studies; they do not add raised printable lettering.

livery/
  Editable SVG at model millimetres, with a 10 mm print scale check. Major
  marking placement follows the dated photograph; reverse side is inferred.
  Colours and lettering font are approximations, not certified decal artwork.

evidence/
  Source record, trace points/transform, manufacturing research, bought-parts
  CSV, component reuse, input hashes, parameters and final verification JSON.
  Source photographs and scanned publications are linked, not redistributed.

EDITING AND ASSEMBLY

Units are millimetres. X runs along the van, Y across it, and Z is above rail.
The origin is at mid-length/mid-width on rail level. L is negative Y; End A is
negative X. Show either Assembled or Exploded. The Explode spreadsheet value
changes only the linked presentation offsets, never physical part geometry.

Edit the geometry and interface cells in Parameters and recompute normally.
Scale records the fixed job scale; it is not a global rescaling control. Representative edits
are measured in the verification records. A field's fixed topology, including
selected fixing-site counts, is not a promise of unlimited parametric changes.
Use the recorded useful ranges and check the resulting solids after edits.

Keep the roof removable. Four M1.6 screws retain the floor; four further screws
hold the bearing blocks. Install complete wheelsets first, then raise each
slotted cosmetic brake pack from below. Use small removable adhesive tacks
at the brake-pack pads and detach the pack before servicing the wheelsets.
The physical path, adhesive choice and running fit still require trials.

REPRODUCE THE MODEL

Tested geometry runtime: FreeCAD 1.0.0 / Open CASCADE 7.8.1, using the Python
version supplied with that FreeCAD installation. The native document itself
does not require these build scripts to reopen or recompute.

Work in a COPY of this entire pack, from its root directory. On the tested
Linux installation the native commands are:

  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vda.py
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py VDA_R01.FCStd --evidence evidence/view_configuration.json
  python3 source/make_layouts.py
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vda.py --work ./validation_work
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vda_exports.py
  python3 source/render_vda.py
  python3 source/make_guide.py

The scripts look for FreeCAD modules in /usr/lib/freecad-python3/lib; adapt that
location to your own installation. Do not run a headless build command inside
an interactive FreeCAD Python console: it explicitly exits when complete.

Optional isolated native build:

  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vda.py --output-dir ./rebuild --native-only

Preview/layout/document helpers need Python 3, numpy, Pillow, trimesh and
WeasyPrint. The mesh renderer compiles its embedded C++ rasteriser with g++;
it requires no Blender, external photo, online texture or font download.
Nimbus Sans is used when installed, with documented render font fallbacks.
make_guide.py embeds illustrations in its editable HTML. No font is bundled.
trace_vda.py preserves the analytical source points and tracing method.

The saved display target is 0.01% View Deviation and 5 degrees. Resin STLs use
0.005 mm absolute / 2 degrees; FDM uses 0.01 mm / 5 degrees. Relative=False.
Requested meshing deflection is not a certified maximum surface-error bound.

After geometry edits, regenerate STEP, STL and 3MF files and rerun the relevant
checks. A previous PASS record does not certify subsequently edited geometry.

RIGHTS AND PROVENANCE

The reconstruction and analytical diagrams are project work. The original
photographers retain their photographs' copyright. Source links and retrieved
file hashes identify the research used without redistributing those images.
The livery record credits the public-domain BR double-arrow redraw carried
from the accepted VBB pack. It does not claim this document is a BR publication.
