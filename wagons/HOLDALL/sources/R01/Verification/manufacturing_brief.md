# Norsk Hydro Holdall R01 — manufacturing brief

Status: provisional manufacturing candidate. Printing, washing, curing, fit, transfer application and track running are **NOT RUN**.

The saved native model and final parameter inventory govern the current interface values. The values below are stated trials and must not be read as measured process compensation.

## Formlabs Form Studio 1

- Envelope: 200 × 125 × 235 mm.
- Material: Alpha Model Resin V1 — recovered project-record selection; current data sheet not inspected.
- Proposed settings: 50 µm proposed; 30 µm only after small-detail trials justify it.
- Parts: Visible hoods, ends, buffers, solebars, cosmetic bogie frames, operating wheels and selected equipment.

Tilt open hood shells so supports touch inner ribs, hidden lower returns or sacrificial pads. Keep exterior panel faces and decal fields clear. Choose actual tilt in the named slicer after suction, support and drain inspection.

Provisional support/raft and handling reserve: 10 mm around a part in an initial bounding-box check. This is an allowance, not a generated support layout.

## Bambu Lab X1C

- Envelope: 256 × 256 × 256 mm.
- Material: Unfilled PLA — provisional functional trial material.
- Proposed settings: 0.4 mm nozzle / 0.12 mm layers proposed for concealed structural pieces.
- Parts: Split frame, splice plates, bogie carriers and bolsters, swivel coupling drawbars.

Final candidate bearing-carrier exports rotate R −90° and L +90° about X so their blind cup bores open upwards, matching the ladder’s bore-axis direction. Other FDM orientations remain candidates: inspect frame ribs, pivot shoulders, blind seats, screw / nut passages, bridges and supports in the actual slicer. No unsupported chassis print is claimed.

Use local support only where a real sliced bridge / overhang requires it. The default fine-detail profile’s 0.2 mm nozzle / 0.08 mm layers remains an available alternative, not a qualification.

## Manufacturing controls

- The delivered native model is authoritative for current fit dimensions. Parameter values below are manufacturing trials, not proven resin shrinkage compensation.
- Keep the two long resin hood shells separate at the central joint. The split FDM frame uses concealed screwed splice plates. Do not print the whole 272 mm wagon as a single resin part.
- A bare geometry fit inside a printer envelope does not prove that its tilted, supported and rafted job fits. No geometry-only 3MF is a prepared slicer job.
- Use open hood undersides for drainage, washing, support removal and curing access. Orient cavities so uncured resin cannot collect; no full wash/cure cycle has been tested.
- Check long-panel straightness and twist before painting. Cure with the process and support strategy established by a coupon; do not assume symmetric shrinkage or apply an undocumented global scale.
- Protect exterior panels, roof shoulders and artwork zones from support scars. Use replaceable fine parts or formed metal where cured resin proves too brittle.
- Paint hoods, fixed ends, frame, bogie cosmetic parts and small fittings separately. Mask seating faces, bearing cups, screw threads, slide interfaces and coupling cavities. Verify paint and adhesive compatibility on a coupon.
- Use the exploded model for part identification. Explosion changes presentation placements only; export physical definitions, never exploded links.
- The NEM provision uses a nominal internal sleeve 3.2 mm wide × 1.75 mm high × 7.1 mm long; its internal ceiling is 8.5 mm above rail. This ceiling is not the socket centre. Real coupling height and retention still require the selected hardware [S11].
- Bogie retention uses a shoulder extending below the bolster to leave 0.15 mm TOTAL geometric axial play above the bought retaining washer. The 5.0 mm outside diameter / 2.2 mm bore / 0.3 mm thick washer is an unmeasured candidate. Physical play, roll, screw torque and the 0.40 mm radial FDM shoulder wall require the actual pivot-retention coupon. The 0.05 mm centre relief at end A establishes the intended two-pad support; it is not a measured running result.
- The added side L guide channel / lower round run and four yellow fittings are separate resin parts. Protect the 0.65 mm round run, 0.30 mm guide flange and 0.40 mm upper-catch bars during support removal. These sections are inferred / manufacturing choices, with physical strength untested. The two 0.45 mm end B handrails are bought formed-wire references, not functional printed wire.
- The side handbrake keeps its inferred 5.5 mm outside diameter but uses a native annular rim and three square spokes, each nominally 0.30 × 0.30 mm, to avoid tangent contacts that caused real native / mesh failures. The inferred hanger is shifted +0.4 mm in X and 0.8 mm outward relative to the earlier draft for geometric curve clearance; the wheel centre remains fixed. These are manufacturing / clearance adjustments, not measured prototype corrections.
- Print one additional actual 16_Handbrake_L part as a 0.30 mm detail trial alongside Coupon_Fine_Operating_Wheel, whose operating-wheel section is 0.40 mm. The extra handbrake uses the same component definition and does not create a ninth coupon definition. Physical handling and durability remain NOT RUN.
- The bogie leaf packs have 0.22 mm nominal thickness and a 0.25 mm radial step, leaving only 0.03 mm nominal separation before the central clamp. The proposed 50 µm resin process has not demonstrated those gaps. Trial one actual BogieA_LeafSideframe_L, inspect the sliced gaps and cured detail, then decide whether a documented geometric or process change is needed. Their six curved model strips are an inferred visual / manufacturing representation; the DB 665 comparator’s 4+1 leaves do not establish 012-4P’s exact arrangement.
- The bearing ladder is a through-hole diameter matrix, not a replica of the carrier’s blind cup / flange seat. Final export-only carrier rotations are −90° about X for R and +90° for L, putting their cup bores upwards like the ladder. Native assembled geometry is unchanged. An actual carrier trial must still qualify blind depth, flange retention and the now-horizontal screw / nut interfaces. Keep as-printed measurements separate from any drilling or reaming.
- The near-end upper-catch peg and matching bore axes moved 0.30 mm inward along X to remove an exact tangent cut at the end-sheet outer face. The corrected nominal side ligament is 0.30 mm. Visible catch form is retained; extended BRep verification is recorded separately from physical strength.
- The planar curve sweep uses centred pivots and nominal fits. The 0.20 mm diametral pivot allowance allows up to 0.10 mm radial displacement; this and print / assembly variation are not deducted from the reported clearances. The 0.15 mm axial play, cant and track twist also require physical validation.
- The model socket mouth is 7.5 mm behind the buffer face. If the coupling shoulder seats there, two nominal No. 18 heads with 8.63 mm shoulder-to-pulling-face length give only 2.26 mm straight buffer gap: 2 × (8.63 − 7.5). Passing 6 / 8 mm virtual-link cases therefore do not qualify that arrangement. Current official No. 20 data give 12.30 mm, implying a nominal 9.60 mm gap under the same unverified seating assumption; the older 2004 supplier sheet gives 11.68 mm, so the actual part must resolve that conflict [S12/S17/S18]. No. 20 has not been qualified as an actual coupled arrangement; measure seating, height and centring, then assess transitions and track running.
- The end B handrail references use 0.45 mm wire with provisional 0.60 mm centreline-radius quarter-circle bends, controlled by EndHandrailBendRadius. These replace sharp intersecting cylinder elbows while retaining the sockets and endpoint stations. Native recompute and export checks qualify the corrected digital geometry; the actual formed-wire material, bend radius, cut length and physical fit remain NOT RUN.

## Fits

| Interface | Trial value | Meaning | Required check |
|---|---:|---|---|
| General hidden locator allowance | 0.150 mm | PER SIDE | Check both mating materials and paint build-up on the actual joint coupon. |
| Central structural gap | 0.300 mm | TOTAL axial gap | Splice plates provide alignment and positive screw retention. |
| Splice peg/socket | 0.150 mm | RADIAL allowance | A 3.2 mm peg receives a nominal 3.5 mm socket; check current source and coupon. |
| Hood centre seam | 0.300 mm | TOTAL axial gap | Hidden lip provides alignment; hoods remain independently removable. |
| Hood centre lip | 0.200 mm | PER MATING FACE, normal to interface | Test both actual A/B interface slices after full cure. |
| Hood-to-end clearance | 0.200 mm | PER END, axial | Inspect end-frame contact after painting; no force-fit. |
| Bogie pivot | 0.200 mm | DIAMETRAL allowance | Nominal 3.0 mm shoulder / 3.2 mm bore; screw and washer must retain without clamping yaw or roll. |
| Bogie retaining washer gap | 0.150 mm | TOTAL vertical axial play | Defined between bolster underside and washer top. Check the actual washer, shoulder strength and screw stack on 92_PivotRetentionCoupon; physical running play NOT RUN. |
| Bearing cup bore | 0.150 mm | DIAMETRAL allowance | Nominal cup body 2.0 mm is unmeasured; measure purchased 4M63 parts before choosing fit. |
| Bearing pocket depth | 0.150 mm | TOTAL axial allowance | Depth is based on a provisional cup body; verify seating and cone position. |
| Axle endplay | 0.100 mm | TOTAL axial play, analytical nominal | Derived from assumed 22 mm cup-mouth spacing and two 2.05 mm cone depths versus a 26 mm axle; not a physical measurement. |
| M1.6 / M2 clearance holes | 0.200 mm | DIAMETRAL allowance | Nominal 1.8 / 2.2 mm holes; test tool access, actual screws and print shrinkage. |
| Hex nut pockets | 0.150 mm | PER FLAT FACE | Nominal M1.6 AF 3.2 and M2 AF 4.0 mm before allowance; measure delivered nuts. |
| Buffer peg/socket | 0.150 mm | RADIAL allowance | 1.5 mm peg in 1.8 mm bore; use a removable adhesive after alignment. |
| Air-pipe guide | 0.125 mm | RADIAL allowance | 0.50 mm wire in 0.75 mm guide; route is inferred and must remain removable. |
| Brake shoe / wheel tread | 0.450 mm | RADIAL geometric gap | Nominal only; flange, lateral play, yaw and real wheel profiles need separate checks. |
| Swivel coupling vertical gap | 0.150 mm | TOTAL vertical running gap | Geometric gap only. Actual screw / washer stack, retention, centring, clip fit and coupling-head operation remain untested. |
| Added guide / lug / handrail / catch locators | 0.200 mm | DIAMETRAL allowance | Guide and lug pegs 0.60 mm in 0.80 mm sockets; end handrail wire 0.45 mm in 0.65 mm sockets; catch pegs 0.40 mm in 0.60 mm sockets. Adhesive, wire bends and replacement access need physical trials. |
| End operating-wheel shaft | 0.075 mm | RADIAL allowance | Ø0.50 mm shaft in Ø0.65 mm end socket. Confirm printed shaft / real pin, adhesive and replacement access. |
| Upper-guide mounting locator | 0.150 mm | RADIAL allowance | Ø0.50 mm locator in Ø0.80 mm end socket. The bracket’s separate Ø0.65 mm shaft bore is for an unconfirmed wire / shaft, not a verified operating linkage. |
| End-step pins | 0.100 mm | RADIAL allowance | Ø0.60 mm pins in Ø0.80 mm sockets; verify cured pin strength and removable retention. |
| Bogie cosmetic sideframe locator | 0.100 mm | RADIAL allowance | Ø0.80 mm locator in Ø1.00 mm carrier hole; appearance part only, with adhesive / hardware fit untested. |

## Materials and hardware

| Item | Quantity | Specification and qualification |
|---|---|---|
| Metal wheelsets | 4 | Alan Gibson 4009 candidate: OO finescale 12 mm plain-disc, steel tyre / plastic centre, 26 mm pinpoint steel axle, 2 mm shaft. Catalogue nominal dimensions; physical profile and candidate applicability unconfirmed. [S10] |
| Brass pinpoint bearings | 8 | Alan Gibson 4M63 candidate, supplied as a 40-pack; cup body, flange and cone dimensions unmeasured. Provisional model envelope: Ø2.0 mm cup body with 2.4 mm total length including the flange region; flange Ø3.2 × 0.4 mm. [S10] |
| M1.6 screws and nuts | 21 fixing positions | 8 bogie carriers + 8 hood feet + 4 end lugs + 1 brake module; M1.6 × 6 mm initial candidates, final length checked against actual stack. Unconfirmed hardware; nominal nut AF 3.2 mm, thickness about 1.3 mm. [Model construction] |
| M2 splice screws and nuts | 4 sets | M2 × 6 mm initial candidate. Confirm head diameter, thread engagement and coupon strength. [Model construction] |
| M2 bogie retention | 2 screws, 2 nuts, 2 thin washers | M2 × 10 mm initial candidate; retaining washer Ø5.0 mm outside / Ø2.2 mm bore / 0.3 mm thick. Unmeasured hardware; the shoulder sets 0.15 mm total geometric axial play. Confirm engagement and torque without crushing the shoulder.. [Model construction] |
| M2 coupling retention | 2 sets | M2 × 10 mm initial candidate. Final screw length, washer and movement require the chosen coupling. [Model construction] |
| Running couplings | 2 | NEM 362 choice remains open. Kadee No. 18 is a dimensional comparison only, not a 600 mm running recommendation; evaluate a longer head after measuring its seating.. The No. 18 nominal equal-car gap is only 2.26 mm under the stated shoulder-seating assumption. No. 20 is an untested longer alternative. Clip retention, height, centring, swing and track running remain NOT RUN.. [S11/S12/S17/S18] |
| Magnets | 0 | Not used in this R01 construction; removable retention uses screws, locators and selected reversible adhesive. NOT APPLICABLE. [Model construction] |
| Wire / replacement fittings | 2 near-end handrails plus pipe / replacements as required | 0.45 mm brass or nickel-silver wire for two end B handrails; provisional model centreline rise 18 mm, approximately 3.05 mm returns and 0.60 mm centreline-radius quarter-circle bends. Use 0.50 mm wire for the inferred through-pipe. Actual bend radius and cut length require a bending trial.. Handrail wire fits nominal 0.65 mm sockets (0.20 mm diametral allowance). Fragile operating details may use metal after the relevant model interface is checked.. [Engineering proposal] |
| Adhesives, paint and transfers | As required | Resin / PLA compatible removable adhesive where servicing is required; separate metallic, blue, yellow and dark paint trials; white-capable transfer printing. All compatibility, adhesion, colour and decal trials NOT RUN. [Engineering proposal] |

## Assembly and access

### 1. Test the interfaces first

Parts: Coupon_BogieBearingFit; Coupon_Hood_Interface_A/B; Coupon_Thin_Panel_and_Foot; 91_JointCoupon_A/B; Coupon_Fine_Operating_Wheel; 92_PivotRetentionCoupon; one extra 16_Handbrake_L as a fine-detail trial; one actual BogieA_LeafSideframe_L and one actual bearing carrier for process qualification.

Measure bought wheels, bearings and fasteners. Print the appropriate small samples in the intended material, orientation and complete cure cycle. Record shrinkage and fit separately; then update the native aliases.

### 2. Join the split frame

Parts: 10_Frame_A; 10_Frame_B; 11_Splice_L/R.

Place both frame halves against a flat datum. Fit the two annular-peg splice plates and four M2 screws / captive nuts. Preserve the total central gap and check twist before tightening.

### 3. Fit the visible frame and equipment

Parts: 12_Solebar_*; 14_AirEquipment; REF_AirPipe; SideL_Guide_Rail_A/B; Yellow_Lug_A/B; Yellow_Loop_A/B.

Paint the separate solebars and equipment before assembly where helpful. Fit the side L guide assemblies and yellow fittings to their own locator sockets; do not copy them to the unobserved side. Retain the brake module with its accessible screw. Use real formed wire for the pipe reference and allow its removal. Retention adhesive and long-guide handling remain untested.

### 4. Build each bogie around real hardware

Parts: BogieA_* and BogieB_*.

Seat measured brass cups in the FDM carriers. Insert each metal wheelset, attach the carriers to the bolster with four M1.6 screws per bogie and check free rotation. Fit cosmetic sideframes and removable brake detail without allowing them to support axle loads.

### 5. Set body support and bogie retention

Parts: BogieA_Bolster; BogieB_Bolster; frame pivots.

Install both bogies using M2 screws and the candidate 5.0 × 2.2 × 0.3 mm washers. The shoulder positions the washer top 0.15 mm below the bogie underside, defining total geometric axial play. End A uses two lateral supports; end B uses central support. Check the 0.40 mm radial shoulder wall, screw torque and actual play on the pivot coupon before assembling the frame. The intended three-point support and resistance to rocking still need a physical running trial.

### 6. Install ends and replaceable fittings

Parts: Fixed_End_A/B; 13_Buffer_*; Operating_Wheel_*; Upper_Guide_*; End_Step_*; 16_Handbrake_L; REF_EndB_Handrail_L/R; EndB_SideL_Upper_Catch.

Fix each end through its two inward lugs. Align buffers to the rail datum and fit replaceable wheels, steps and brackets. Form the two end B handrails from 0.45 mm wire to a trial jig using the provisional 0.60 mm centreline bend radius, then fit the observed upper catch. Qualify the real bend before cutting a batch. Do not add a reflected handrail or catch to the unobserved end. Prototype screw-coupling, hose routing and lower coupling-area detail remain incomplete.

### 7. Fit and test the coupling choice

Parts: 15_NEM_Drawbar_A/B; bought coupling heads.

Retain the swivelling drawbars with accessible M2 fixings. Check the chosen clips, pulling-face height, yaw, buffer interaction and reverse curves using the assembled real stock. The digital sleeve is a dimensional provision only.

### 8. Paint and letter the hoods separately

Parts: Hood_A; Hood_B; artwork/*.svg.

Finish and inspect the long open shells before painting. Use the supplied one-side comparative artwork only with its uncertainty record. Keep central lip, mounting feet, screw passages and end clearances free of paint build-up.

### 9. Close the body and preserve service access

Parts: Hood_A/B and eight hood fixings.

Engage the central manufacturing lip without force and lower the hoods onto the frame. Insert the M1.6 screws from below. Verify the removal path after the ends, bogies and fittings are fitted; do not glue the removable hoods shut.

### 10. Validate the physical model

Parts: Complete assembly.

Record printing, washing, curing, fit, paint and transfer results. Test straight track, the documented curve radii, transitions, reverse curves and representative coupled stock. None of those outcomes follows from a static digital sweep.

## Physical checks

- Slicer setup and actual layer previews: NOT RUN
- Resin printing: NOT RUN
- FDM printing: NOT RUN
- Washing and curing: NOT RUN
- Long-shell distortion: NOT RUN
- Joint and bearing fits: NOT RUN
- Bogie rocking and retention: NOT RUN
- Wheelset replacement with real hardware: NOT RUN
- Coupling clip and height: NOT RUN
- Painting and adhesive compatibility: NOT RUN
- Transfer printing and application: NOT RUN
- Straight and curved track running: NOT RUN
- Reverse-curve running with representative stock: NOT RUN
