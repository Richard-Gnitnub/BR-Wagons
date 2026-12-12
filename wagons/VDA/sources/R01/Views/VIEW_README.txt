VDA R01 — MODEL VIEWS

assembled.png: Railfreight 210283 paint study on the actual assembled meshes.
exploded.png: the same meshes, translated by native manifest exploded offsets.
side_a.png / side_b.png: photographed side L and inferred counterpart side R.
end_a.png / end_b.png: the two ends, with same-design framing and inferred fittings.
roof.png / underframe.png: orthographic plan views from above and below.
underside.png: oblique inspection of the removable floor, running gear and brakes.
door_detail.png: central sliding pair, joints, runners and operating recesses.
cupboard_detail.png: adjacent hinged pair, hinge straps and operating recess.
end_detail.png: roof/end-framing relationship and headstock continuation.
suspension_detail.png: long links, leaf pack, roller-box cap and cosmetic disc.
six_views.png: both sides, both ends, roof and underframe together.
preview.png: assembled and exploded views together.

REPRODUCIBILITY
Run python3 source/render_vda.py from any working directory. Requires NumPy,
Pillow and a C++17 compiler named g++. The temporary CPU raster library is built
locally; no Blender, online rendering or image-generation service is used.
--quick renders the assembled view, --detail the four detail views, and --mode
NAME renders one named view. A complete run updates both montages.

render_provenance.json records source mesh SHA-256 values as loaded, the renderer
hash, camera directions, crop boxes, native offset usage and viewport sizes.
Mesh vertices are unchanged. Edge lines follow actual triangle adjacencies and
surface angles; the renderer adds no geometric detail or smoothing. The assembly
STLs already carry the tessellation set by the model build. Downward inspection
views use neutral inspection colours and a light below the wagon to expose the
underframe detail. Their pale floor/grey equipment do not prescribe paint colours;
assembled, exploded, side, end and detail livery views retain the black underframe.

PAINT AND REFERENCE PARTS
Branding and identity are flat paint overlays. They are absent from the printable
geometry. Nimbus Sans approximates the lettering; no font file is redistributed.
The dated photograph establishes side L's major markings. The reverse arrangement
and exact dated end condition remain unconfirmed. Unreadable fine stencils are
omitted, not invented. See livery/LIVERY_README.txt and the evidence record.

Native FreeCAD display colours are assigned per face and therefore approximate
the red/grey division on faces spanning that boundary. These preview images use
an analytic paint mask at Parameters.RailfreightBandBottom (Z = 34.20 mm by
default), evaluated on each visible surface sample. Its boundary follows that
parameter within raster resolution. This distinction changes no CAD geometry.

Bought-wheel envelopes, metal screw-coupling references and wire pipework appear
in assembly views. These are not supplied as printed running components. Wheels
are schematic envelopes for the nominated PS34 candidate, not a measured supplier
model. Pictures do not certify bearing fit, post-cure dimensions or running.
The model's coupon parts are deliberately absent from assembly views.
