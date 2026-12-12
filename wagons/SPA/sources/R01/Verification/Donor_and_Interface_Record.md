# Donor and interface record

The installed FreeCAD opened the delivered OCA T05, OBA R01 and BFA R01 documents. The checks read the native axle, headstock, buffer and coupling references. The SPA builder creates new solids without a donor-file dependency. Existing releases remain untouched.

| Master inspected | Matched datum, method or comparison | SPA decision |
| --- | --- | --- |
| OCA Wagon T05 | Wheelbase 82.9396, over headstocks 137.1391, buffer pilots centred at Z 13.9108 and Y ±11.2467. Six doors, narrow stanchions, separately supported axle cartridges. | Reuse the verified installation datums where the original SP020A drawing independently agrees. Rebuild shallower straight SPA solebars, three pressed steel doors per side, spring cartridges, chequer deck, disc brake package, hydraulic heads, separate screw-fit axle seats and end structure. The T05 file has buffer pilots and future M2 provision. Its mixed running envelope uses specified proxy hardware. |
| BR OBA R01 | Wheelbase 82.9396, over headstocks 137.1391, buffer projection 6.8241 and head Ø5.9974 coincide. Separate visible and functional components, longitudinal axle carrier mounting and long head trial inform the SPA method. The OBA uses 12 mm wheels and nominal WPY54 cups with separate stepped flanges. | Reuse matching interface concepts and buffer dimensions. Reconstruct native barrel, plunger and head for the SPA Z datum 13.9108 instead of OBA 13.7795. No drop-in carrier reuse. The SPA axle seat, pilot and 12.493 mm reference wheel require hardware coupon checks. The OBA plank door/body and turnover fittings are specific to that wagon. |
| BR BFA R01 | Native 160 mm bogie centres, buffer faces X ±110.8241, Y ±11.2467 and Z 13.9108, coupling pivot X ±104.5. | Mixed running comparison only. |

## Working model interfaces

- The 12.493 mm tread reference follows the original 952 mm rolling diameter. Use a measured OO metal wheelset near this diameter, 26.00 mm point span and nominal 14.50 mm back-to-back. Brass cups are Ø2.00 body trial references. The printed pocket is Ø2.12, or 0.12 mm over the assumed body diameter. Different axle tips and cup cones need a separate fit check. Use the split bearings to fit and service each axle without flexing the entire frame.
- The door heel provides a 7.30 × 1.25 mm footprint. The 7.70 × 1.45 mm socket allows 0.40 mm total longitudinal and 0.20 mm total transverse movement before adhesive. A hidden inner strengthening heel extends above the deck. The headstock tongue and counterbore have separate fit coupons.
- The coupling pocket's trial cavity is 3.35 × 1.72 mm. The nominal roof sits 8.50 mm above rail. Use the specified M1.4 pivot and measure the head, washer, yaw and pulling face with physical hardware. The installed envelope targets ±15° and 3.25 mm pulling-face reach beyond each buffer plane. The coupling reach gauges are assembly references.
- Two Ø1.50 mm pegs on X ±32 register in blind Ø1.75 seats. Nominal depth is 0.90 mm. There is 0.25 mm diametral clearance and no positive latch. Gravity seats the load. Lateral registration and lift-out have digital checks. Retention on gradients and reversals needs physical trials.
- At 505 mm radius the tested 3.25 mm pulling-face offset is a digital candidate on a steady arc. The provisional running restrictions appear in `RUNNING.md`. The guide records the intended operating angles and the narrower short-head restriction.

## Native donor files opened

| File | SHA-256 |
| --- | --- |
| `OCA_Wagon_T05.FCStd` | `f982030e305fdca5d8b8e80f0d7472d242e1f9475ebb35754bca0854a33652ef` |
| `BR_OBA_R01.FCStd` | `d13443a8dd6d81a6fe823f239d66f4c17fd3a43451b8c7c8d2d24461322eef77` |
| `BR_BFA_R01.FCStd` | `5ecf07a3c11c9a6173892ada3165236886843ba407c46bdbcd27144a3f43169b` |
