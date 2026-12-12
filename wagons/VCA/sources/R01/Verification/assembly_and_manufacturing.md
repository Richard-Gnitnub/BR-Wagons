# VCA R01 — assembly and manufacturing

## What the model contains

The assembly has **25 printable vehicle components: 20 resin parts and five FDM parts**. Four additional coupons support process and fit trials. The body incorporates the two closed sliding-door leaves on each side; the separate roof lifts off to provide access. The cosmetic springs, handbrake levers and brake discs remain stationary.

| Process | Vehicle parts | Quantity |
|---|---|---:|
| Resin | Body shell; removable roof | 1 each |
| Resin | Solebars; headstocks; handbrake levers | 2 each |
| Resin | Suspension/axlebox units; hydraulic buffers | 4 each |
| Resin | Cosmetic disc-brake packs | 2 |
| Resin | Air reservoir; brake cylinder | 1 each |
| FDM | Structural floor | 1 |
| FDM | Removable bearing blocks | 4 |

The native screw-coupling, air-pipe and wheel/axle objects are **bought-component references**, excluded from production part exports. The printed disc packs provide an approximation of the brake appearance; they do not rotate with the wheels or operate as brakes. Exact rotor fastener counts, caliper sections and hidden pipe routing remain open.

## Printer and material basis

Formlabs confirms the **Form Studio 1** with a nominal **200 × 125 × 235 mm** build volume, **35 µm XY pixels** and a material-dependent **25–250 µm** layer range. Pixel size does not establish the smallest useful printed fitting. The design guide linked from the printer's specifications describes tests with Grey Resin V5 on Form 4; those feature limits have not been demonstrated for this Studio 1 model. [M1–M2]

The user's actual resin has not been confirmed. Alpha Model Resin V1 at 50 µm is a proposed initial trial, subject to its available Studio 1 profile. The native allowances and coupons remain provisional. No shrinkage scaling has been applied.

The functional-parts proposal is **Bambu Lab X1C, unfilled PLA, 0.4 mm nozzle and 0.12 mm layers**. The machine's official build volume is 256 mm in each axis and its supplied nozzle is 0.4 mm. This does not verify the nozzle currently installed in the user's printer. A 0.2 mm nozzle is known to be available from earlier project context; changing nozzle or material requires a new fit coupon. [M3]

Current CAD choices include a 0.9 mm body wall, 0.8 mm radial roof skin, 1.5 mm FDM floor and 0.15 mm per-side roof-joint allowance. These are component design choices, not measured process limits. Small relief reaches 0.08 mm on supported fixing heads, so evaluate it after curing and the intended primer coat.

## Bought-in parts

Quantities below complete one vehicle. The sizes describe the model's nominal provision; no bought hardware has been measured during this work.

| Item | Quantity | Provision and unresolved fit |
|---|---:|---|
| OO wheelsets | 2 | Model tread diameter 12.5 mm; 26 mm pinpoint axle length; 2 mm shaft. Nominal back-to-back 14.5 mm, tyre width 2.5 mm and flange thickness 0.6 mm are envelopes. The final native wheel reference allows 0.6 mm radial flange depth. Measure the actual product before making carriers. |
| Brass pinpoint bearings | 4 | Retained trial pocket: 2.15 mm diameter × 2.8 mm depth; flange seat 3.2 mm diameter × 0.4 mm depth. Actual bearing barrel, flange and internal cone depth remain unmeasured. |
| M1.6 machine screws for body/floor | 4 | Trial 4 mm under-head length. Model uses 1.8 mm through holes and 3.4 mm counterbores; nominal cap-head envelope 3.0 mm diameter × 1.6 mm high. Verify engagement with the chosen nuts. |
| M1.6 nuts for body feet | 4 | Model nominal 3.2 mm across flats, plus twice the 0.15 mm joint allowance in the pocket. Nut-pocket depth 1.55 mm; check actual nut thickness. |
| M1.6 machine screws for bearing blocks | 4 | Trial 4 mm under-head length gives approximately 2.5 mm engagement beyond the 1.5 mm floor. Blocks have 1.25 mm pilot holes for hand tapping; floor holes are 1.9 mm. Actual screw/printed-thread fit remains unproved. |
| Fine BR screw couplings | 2 | Headstock pilot opening 1.2 × 2.2 mm. Select and measure the coupling shank before adapting the slot. No NEM socket is supplied. |
| Formed wire/flexible hose for air line | 1 route | Nominal 0.55 mm diameter; allow roughly 200 mm of stock for bending and trimming. The displayed route is inferred. Do not substitute it for a verified prototype plumbing drawing. |
| Fine wire / thin metal for optional fitting replacements | As needed | Approximately 0.3–0.4 mm wire can replace vulnerable handles or small handrails; thin formed metal can replace the two lamp irons. The shell already includes cosmetic versions. Prepare holes after checking the actual wire. |

The BR diagram's 952 mm wheel diameter scales to **12.4934 mm**. The 12.5 mm model envelope differs by +0.0066 mm. Alan Gibson's catalogue confirms its 26 mm pinpoint/2 mm shaft convention, but its listed 12 mm wheel products do not certify this model's 12.5 mm envelope. Its 4M63 bearing catalogue entry also does not establish the pocket dimensions above. [M4]

Peters Spares PS157 is an alternative bearing with published external dimensions, but it has not been selected for the model: the product page states 2 mm wide, 2.5 mm long, 2.25 mm insertable and a 3 × 0.25 mm flange. Internal cone depth and tolerances remain unspecified. The retained carrier must be adapted from actual measurements if this or another bearing is used. [M5]

## Print the four coupons first

| Filename / part ID | What it establishes |
|---|---|
| `Bearing_Fit_Coupon` | Three FDM sockets, read from the notched end: 2.05, 2.15 and 2.25 mm. All retain the 2.8 mm depth and 3.2 × 0.4 mm flange recess. Match the carrier material, orientation and dimensional compensation. This coupon does not establish axle end float. |
| `91_VCA_BodyJointCoupon` | Actual end/body section cut with a 16 mm window; resulting model length 14.90 mm. |
| `92_VCA_RoofJointCoupon` | Matching actual roof section, resulting model length 14.25 mm. Test together after the full wash/cure cycle; the shared `JointClearance` controls the fit. |
| `90_VCA_ResinDetailCoupon` | Four columns with relief heights 0.08/0.12/0.16/0.20 mm and upright wall sections 0.25/0.35/0.45/0.55 mm. Raised dots identify columns 1–4. Inspect the 0.22 mm diameter fixing heads and 0.18 mm wide ribs after primer. |

Record resin/filament, layer height, orientation, washing, curing, measured dimensions and selected fit. Use the coupons to change the relevant native parameters; a successful coupon export does not qualify the full wagon.

The cosmetic disc annuli are 0.20 mm thick, below the detail coupon's thinnest 0.25 mm upright wall. Print one actual `Disc_Brakes_A` and one `Suspension_AL` as early geometry trials before committing to all running-gear parts. Their survival during support removal, curing and handling remains **NOT RUN**; the general detail coupon does not establish these limits.

The FDM floor export places its flat body-facing surface towards the bed; carrier exports present the bearing mouths upwards. Resin STLs are translated to a non-negative Z datum but still require an appropriate orientation and supports. Protect external panels, roof surfaces and small fittings by placing supports on accessible internal faces where practical. The supplied 3MF files contain geometry and layout only, not a validated PreForm or Bambu machine job.

## Assembly sequence

1. **Resolve the hardware and coupon fits.** Measure both wheelsets, all four bearings, screw heads and nuts. Check wheel back-to-back and flange dimensions. Adjust the native bearing and wheel envelopes if the bought items differ. Complete the resin roof-joint and detail trials before committing to the body and roof.
2. **Prepare the body and roof.** Wash and cure resin parts to the selected material's instructions. Clear the captive-nut pockets and trial the four nuts. Keep adhesive away from threads. Confirm that the roof locators enter freely after curing; retain the roof as a removable cover.
3. **Prepare the floor and carriers.** Clear the floor's eight fastening holes. Finish and hand-tap the four carrier pilot holes for the chosen screws. Trial each brass bearing in its socket. Avoid forcing an unproved press fit into a printed part.
4. **Fit the fixed underframe detail.** Bond the two solebars and headstocks to the floor, then attach the four cosmetic suspension units using their upper tabs. Add the separate reservoir, cylinder and side levers. Check that no adhesive reaches bearing sockets, fastener seats or removable brake-pack attachment faces. Fit the buffers into their headstock locating holes.
5. **Install complete wheelsets and their carriers.** With the floor accessible and the brake packs detached, place bearings and carriers around each complete wheelset, then bring the wheelset/carrier assembly into position from below. Install the four carrier screws from the upper face of the floor. The nominal geometry supports this sequence; the actual pointed-axle/bearing fit still needs a bench trial. Confirm free rotation and useful end float without springing the resin suspension units apart.
6. **Fit the disc packs last.** Raise each cosmetic brake pack from below. Its open upper slots admit the nominal axle shaft. Use a removable attachment at the floor pads so the pack can come off for wheelset servicing. Confirm clearance through a full rotation of the actual wheels; the stationary discs must not rub.
7. **Fit the bought couplings and air line.** Trial the coupling shanks before fixing them. Form and trim the air line against the displayed reference and accessible floor/headstock seats. Check clearance around couplings, buffers and any brake detail.
8. **Join body and underframe.** Seat the shell above the floor and install the four body screws from below into the captive nuts. These screws are separate from the carrier screws. Use the open roof for observation and adjustment. Refit the removable roof after checking the assembly, then apply the chosen finish and transfers using the qualified livery sheet.

The downward removal path for the assembled underframe and the upward removal of the roof preserve access to the eight structural screws. The underframe parts meet by designed faces; the final CAD verification record identifies their checked clearances. In particular, the VCA's shortened inward solebar flanges and the disc-to-carrier offsets each provide a nominal 0.15 mm allowance. These are manufacturing changes within this VCA project.

## Servicing

Remove the roof before working on the carrier screws. For full access, remove the four body-to-floor screws from below and separate the shell from the underframe. Detach the affected brake pack before removing a wheelset. Undo its two carrier screws and lower the complete wheelset/carrier assembly; do not bend the cosmetic W-irons or long links to force the axle out. Recheck free running after reassembly and after painting.

## Checks still required

**PreForm slicing/support review, Bambu Studio slicing, physical printing, washing/cure results, measured roof fit, actual screw and bearing fit, wheelset installation, rolling tests and curve/pointwork running are NOT RUN.** The files establish CAD geometry and the checks recorded in the final verification reports. They do not establish a completed working vehicle.

## Sources

- **M1 — Formlabs printer specifications:** https://formlabs.com/uk/3d-printers/resin/tech-specs/
- **M2 — Formlabs Form 4 design guide and stated test conditions:** https://formlabs.com/support/Design-specifications-for-3D-models-Form-4-generation/
- **M3 — Bambu Lab X1C technical specifications:** https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf?v=20250329040136
- **M4 — Alan Gibson official catalogue, carriage/wagon wheels and bearings:** https://www.alangibsonworkshop.com/catalogue.pdf
- **M5 — Peters Spares PS157 product specification:** https://www.petersspares.com/p/peters-spares-ps157-shouldered-brass-bearings-pk40-oo-gauge
- **Model-specific dimensions and divisions:** `source/build_vca.py`, `source/vca_body.py`, `source/vca_chassis.py`; final component manifest and verification records.
