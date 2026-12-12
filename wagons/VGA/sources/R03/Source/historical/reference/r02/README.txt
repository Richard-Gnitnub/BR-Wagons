VGA R02 — scaled reference tracing
===================================

The source photographs and original BR diagram crop remain unchanged one level
above this directory. These images add measured-pixel annotations and a bounded
affine alignment; they do not constitute a photogrammetric survey.

210550_side_trace.png and 210550_affine_aligned.png use the two axle centres and
the BR 9,000 mm wheelbase. The image axle line is sheared horizontal. X positions
are scale estimates. Z positions still include uncorrected foreshortening and
parallax; they do not replace the verified principal CAD datums.

210550_detail_traces.png records paired fastener marks, the inclined long links
and visible-side handbrake lever/keeper. The lower fastener rows are weathered;
completing the repetition is explicitly inferred. Opposite-side handbrake
arrangement is not established by this photograph.
The dark lever-root endpoint is not a clearly resolved pivot pin. Its estimated
height has approximately +/-0.8 mm uncertainty. The separate 210650 corroborating
crop supports the low visible root but does not establish concealed linkage.

VG001C_end_trace.png calibrates the drawing axes separately against its stated
2,730 mm width and 3,874 mm height. Undimensioned flange widths, support levels and
rod positions remain approximate because the vehicle diagram is schematic.
VG001C_end_trace_compact.png repeats the same traced marks for the A4 report.

210633_end_detail_trace.png supports section/depth relationships. A dark cap
opening cannot distinguish a through-hole from a blind recess. The exact flange
section depth and concealed operating mechanism remain unresolved.

Photographs: Hugh Llewelyn, Didcot, 1 May 2010, CC BY-SA 2.0.
https://creativecommons.org/licenses/by-sa/2.0/
210650_lever_corroboration.png is derived from Geof Sheppard's photograph,
Didcot, 12 April 2015, CC BY-SA 4.0.
https://creativecommons.org/licenses/by-sa/4.0/
Photographic derivatives retain their source licence and attribution. Source URLs,
pixel landmarks, transforms, hashes and uncertainty are in
../../guide/r02/prototype_trace_evidence.json. The original BR diagram is
attributed to BRB (Residual) Ltd / Chris Dugdale / Barrowmore MRG.

Run build_trace_evidence.py with Python 3, Pillow, numpy and matplotlib to
recreate the trace images and dimension records. No image-generation model,
mesh smoothing or fabricated photographic detail was used.
