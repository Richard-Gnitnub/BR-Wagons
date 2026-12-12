# VCA R01 — manufacturing research and provisional engineering allowances

Research date: 25 November 2026. These notes distinguish published specifications from project design choices. No printer, resin, wheelset or bearing has been physically inspected or measured in this session. No slicing, printing, curing, fit or running trials have been performed.

## Confirmed printer identity

The user’s “Formlabs Studio 1” is the **Formlabs Form Studio 1**, a real current printer announced on 14 October 2026. Official specifications give a **200 × 125 × 235 mm** nominal build volume, **35 µm** XY pixel size and **25–250 µm** layer-thickness range (material-dependent). These specifications establish machine capability; they do not prove a 35 µm free-standing feature or the user's cured fit. The actual resin and supported layer settings remain unconfirmed.

Sources:

- Formlabs press release: https://formlabs.com/uk/company/press/formlabs-introduces-form-studio-1/
- Official product: https://formlabs.com/3d-printers/form-studio-1/
- Official specifications: https://formlabs.com/uk/3d-printers/resin/tech-specs/
- Official maximum-part-size guidance: https://formlabs.com/uk/support/What-is-the-largest-part-I-can-print-on-a-Formlabs-printer/

The Form Studio 1 specifications page links to a **Form 4** design guide. That guide explicitly derives its feature tests from **Grey Resin V5, 50 µm layers, Form 4**. Therefore its 0.2 mm walls, 0.1 mm embossed details, 0.15 mm engraved details and 0.4 mm print-in-place gap must **not** be presented as validated Form Studio 1 limits. The last is a print-in-place separation rule, not a universal fit clearance for separately cured parts.

Guide: https://formlabs.com/support/Design-specifications-for-3D-models-Form-4-generation/

Bambu Lab X1C official specifications state **256 × 256 × 256 mm** nominal build volume and **0.4 mm** included nozzle. User context records a 0.2 mm nozzle available and 0.4 mm fitted previously; current nozzle, filament brand, material condition and slicer profile are unverified.

Official specifications: https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf?v=20250329040136

## Proposed project choices — provisional, not measured printer limits

The reference pack, once read, takes priority. Suggested starting values for an OO van, subject to design-specific review:

| Feature | Provisional nominal CAD choice | Reason / next proof |
|---|---:|---|
| Resin side and end panels | 1.0–1.2 mm | Handling stiffness; reinforce discretely on the inside |
| Resin roof skin | 1.0 mm with edge location ribs | Avoid fragile edge and support-removal damage |
| Separate door leaves | 0.9–1.0 mm backing | Ribs add stiffness; closed-door representation avoids unproved sliding mechanism |
| Resin locating pins | 1.5–2.0 mm diameter, short lead-in | Prove matching socket with fit coupon |
| Resin shallow relief | 0.15 mm high, 0.25 mm minimum width | Starting design choice; test before assuming visibility after primer |
| Recessed grooves | 0.20 mm wide/deep | Starting design choice; verify against prototype and primer |
| Exposed printed rods | Avoid below 0.5 mm diameter unless very short | Prefer 0.3–0.4 mm metal wire where authentic geometry demands finer sections |
| Resin fit allowance | Start at 0.15 mm per mating side | Separately printed parts; coupon alternatives 0.05–0.30 mm per side |
| FDM main deck/structural web | 1.8–2.0 mm | Functional strength; keep fine visible fittings in resin |
| FDM thin structural wall | 1.2–1.6 mm | Suits multiple extrusion paths with provisional 0.4 mm nozzle |
| FDM fit allowance | Start at 0.20 mm per side | Coupon alternatives 0.10–0.35 mm per side |
| Wire pilot holes | 0.50 mm CAD for 0.3–0.4 mm wire, finish with drill | Tiny printed holes may partly close; drilling restores intended size |

These are engineering recommendations, not guarantees. Use no shrinkage factor until the chosen resin, exposure, orientation, washing and curing cycle have been tested. Fit should be judged only after full post-processing and before primer; add allowance where painted mating faces cannot be avoided.

## Useful coupons

1. **Locator fit coupon**: 2.00 mm male pin with 2.10, 2.20, 2.30, 2.40, 2.50 and 2.60 mm sockets. Each clearance is total diametral clearance, so per-side clearance is half. Add 0.3 mm entry chamfers. Print sockets in vertical and horizontal orientations where practical.
2. **Roof/body lap coupon**: short segment of the actual chosen joint, duplicated at 0.10, 0.15, 0.20 and 0.25 mm per-side clearance. This measures the real joint, not just round-pin behaviour.
3. **Detail coupon**: raised and recessed bars, widths 0.15/0.20/0.25/0.30 mm; heights/depths 0.10/0.15/0.20 mm; rivet heads 0.25/0.30/0.40/0.50 mm. Repeat on a tilted surface. Inspect after the intended primer coat.
4. **Bearing socket coupon**: sockets around the selected nominal barrel diameter, e.g. 1.95/2.00/2.05/2.10/2.15 mm for a nominal 2 mm barrel. Include the correct flange recess and insertion depth. Do not rely on an uncalibrated press fit in brittle resin.
5. **Axle carrier test pair**: adjustable carrier separation around the selected wheelset and bearing cone depth. Check axle end float, wheel back-to-back, flange clearance and free running before printing the complete body.

Record the actual measured pin/socket sizes after curing, resin name/batch, layer height, orientation, wash/cure cycle and selected clearance. Coupon files alone do not validate the production parts.

## Bought-in running components

### Wheelsets

Alan Gibson's own catalogue documents OO finescale carriage/wagon wheelsets on **26 mm pinpoint axles, 2 mm shaft diameter**. The range includes **4002 12 mm three-hole discs** and **4009 12 mm plain discs**. A four-wheel van needs two wheelsets. Choose the type and diameter only after the selected VCA drawing and photographs establish them; this note does not establish the VCA wheel size.

Manufacturer source (printed catalogue p. 8; PDF page 8): https://www.alangibsonworkshop.com/catalogue.pdf

These are published nominal dimensions, **not measurements of the user's wheelsets**. Back-to-back, tyre width, flange diameter, pinpoint cone geometry and allowable end float remain open. Model the wheel envelopes conservatively and label them nominal. Do not infer a complete wheel profile from the nominal tread diameter.

### Bearings

Alan Gibson documents **4M63** pinpoint bearings, with flangeless **4M63F** and waisted **4M63W** alternatives, but the inspected catalogue does not give the outside diameter or depth. Do not claim those dimensions as measured or confirmed.

An alternative with published external dimensions is **Peters Spares PS157 shouldered brass bearings**: the supplier's own product page states **2 mm wide; 2.5 mm long; 2.25 mm insertable; flange 3 mm / 0.25 mm**. Interpret “2 mm wide” as the proposed nominal barrel diameter only after inspecting the actual part; the page supplies no engineering drawing, cone depth or manufacturing tolerance. The user has not selected or supplied this bearing.

Supplier/brand-owner source: https://www.petersspares.com/p/peters-spares-ps157-shouldered-brass-bearings-pk40-oo-gauge

The model must not set axle-centre separation from barrel length alone: the internal cone seat determines the axle's supported position. A removable bearing carrier with adjustable/slotted location or a shim provision is preferable until measured hardware is available.

### Other bought-in items

- 0.3 and 0.4 mm brass or nickel-silver wire for handrails, door handles and small pipework where the prototype warrants it.
- Thin etched or formed metal for exposed lamp irons and vulnerable steps, if printed equivalents would need conspicuous thickening.
- User-selected coupling system; a nominal envelope and removable adaptor are appropriate until confirmed. Do not assert NEM interchangeability without checking the relevant dimensions and height.
- Small screws, washers and nuts for removable underframe/carriers. Decide screw size from accessible bosses and material thickness; record chosen hardware and pilot/clearance-hole strategy.

## Verification reporting

Separate: CAD envelope check; coupon exported; coupon sliced; coupon printed; washed/cured; measured fit; bearing fit; wheel installation; bench rolling; curve/pointwork running. All physical stages are **NOT RUN** in this session. A valid watertight STL proves mesh integrity, not print success or reliable running.

## Available runtime check

The environment has `/usr/bin/freecad` and `/usr/bin/freecadcmd`. Import through `/usr/bin/python3` with `/usr/lib/freecad/lib` works and reports FreeCAD **1.0.0**. System Python is **3.13.5**; the separate default `python3` reports 3.12.14. Use the system interpreter for this FreeCAD library. This is an environment observation, not a claim that GUI inspection has occurred.

## Adopted VCA R01 choices after prototype research

BR VC010A/VC010D specifies 952 mm prototype wheels, which scale to 12.4934 mm. The native model uses a **12.5 mm nominal tread envelope**, a deliberate +0.0066 mm diameter adjustment. The 12 mm catalogue wheelsets discussed above are examples of documented axle construction, not a confirmed matching purchase for this VCA. No exact wheelset product has been accepted or measured; use the actual wheel diameter, flange, tyre width, back-to-back, axle length and pinpoint dimensions before printing the carriers.

The model retains the VBB trial carrier sockets (2.15 mm diameter × 2.8 mm depth; 3.2 × 0.4 mm flange seat), 26 mm axle convention and 22 mm carrier-mouth spacing. Those sockets are not silently redefined as a PS157 fit. The existing three-size bearing coupon is delivered to resolve the actual bought bearing.

For the VCA's long-link suspension, the cosmetic solebar's inward flange reach reduces from the donor's 2.35 mm to 1.80 mm. This leaves a nominal 0.15 mm gap to the adjacent upper suspension guides and tabs while retaining the external solebar face. The stationary cosmetic brake discs likewise have an explicit 0.15 mm axial gap to the bearing-carrier mouths. These are VCA manufacturing adjustments; the final verification record reports the measured CAD clearances.

No global resin shrinkage factor has been applied. Source-level wall, relief and clearance values remain provisional until the chosen resin and cured coupons establish real performance.
