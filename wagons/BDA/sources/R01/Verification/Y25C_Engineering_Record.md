# BDA 950423 fabricated Y25C

## Evidence and reconstruction

LTSV Profile 25 records fabricated Y25C bogies with tread brakes on the prototype conversion and identifies the first part of Shildon lot 3925 as essentially equivalent to the Ashford production wagons. Tom Young’s 2 May 1987 photograph identifies 950423 as the lever-brake wagon modelled. BR diagram BD006C Issue 1 confirms the lot configuration, including Y25C primary coil suspension and air-block and hand-lever brakes. It does not depict the bogie-frame plate layout or confirm the exact bogie components fitted to 950423 on 2 May 1987. 
[Profile 25](https://www.ltsv.com/downloads/w_profile_025.pdf) · [Shildon lot 3925](https://www.ltsv.com/rd/lot_detail.php?id=LBW-3925) · [BR Book 320 Part 1, BD006C Issue 1, scan p. 92](http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part1Issue.pdf)

The deck-side photograph establishes the bogie arrangement and appearance at wagon level. The open fabricated sideframe webs, set-back top flanges, spring retainers, axlebox bodies, end ties and part proportions use comparative reconstruction. The BD006C sheet labels 1,800 mm axle spacing, 920 mm wheel diameter, 2,000 mm journal centres and 130 mm roller-bearing journals. At OO these scale to 23.622, 12.073, 26.247 and 1.706 mm respectively. A modern Y25-family drawing supports the axle spacing and wheel diameter independently and informs the comparative frame form.
[Modern Y25 reference drawing](https://www.parostroj.net/archiv/vykresy/Y25Lsd1.pdf)

RAIB’s report on BFA 950544, a related ex-BDA, shows a Y25 clasp arrangement with two blocks per wheel, brake beams, hangers, pins and safety straps. The native clasp gear includes those forms as comparative engineering detail. Exact dimensions, component cross-sections and the linkage route on 950423 remain inferred. The 1987 lever-brake condition uses no bogie handwheel or disc hardware.
[RAIB Bulletin 03/2011, Figure 2](https://assets.publishing.service.gov.uk/media/547c8fe340f0b60241000171/110824_B032011_Dalchalm.pdf) · [Paul Bartlett’s lever-brake gallery](https://paulbartlett.zenfolio.com/bdalever)

## Model and interfaces

| Feature | R01 basis |
|---|---|
| Axle spacing | 23.622 mm at 1:76.2 |
| Centre transom | Concealed FDM part. Support plane Z 12.25 mm above rail, 3.20 mm yaw bore for the 3.00 mm body shoulder. Z 9.30 mm shoulder end and Z 9.45 mm bearing face allow 0.15 mm nominal total retained axial movement |
| Bearing rows | Two removable FDM carriers per bogie. One M1.6 screw per carrier, 1.76 × 2.56 mm clearance slot, 1.25 mm transom pilot, native guides to limit twist |
| Bearings | 3SMR MU23 brass top-hat cups. Supplier dimensions are 2.00 mm barrel, 3.00 mm flange, 2.50 mm length. CAD cone depth 1.60 mm and flange thickness 0.25 mm are assumptions |
| Wheelsets | Alan Gibson 4002 candidate. 12 mm 3-hole OO wheels on 26 × 2 mm pinpoint axle. CAD represents the axle with a 1.88 mm shaft proxy and inferred tyre and point profiles |
| Carrier seats | 2.10 mm bore, 3.10 mm flange recess and 0.30 mm available depth. The 0.10 mm diameter allowance is total |
| Wheelset setting | Nominal 14.4 mm back-to-back and 0.14 mm based on the provisional pin and cone datums. Measure wheel profiles, cup geometry and actual free end float before use |
| Visible fabricated details | Separate resin sideframes, end ties, wheelset suspension packs and clasp assemblies. Bolt and coil details have analytic geometry and live axle-centred native placements |

The BAA/BBA methods inform the serviceable bearing carriers, bought brass cups, adjustable seats and split resin/FDM construction. These new shapes have their own Y25 wheelbase and silhouette. The fabricated Y25C uses independently authored geometry. The cup shares the donor’s nominal part specification. Wheelsets remain different stock under the selected BDA design.
[3SMR MU23](https://www.3smr.co.uk/wheelstock.html) · [Alan Gibson 4002](https://www.alangibsonworkshop.com/Catalogue.pdf)

## Digital verification scope

The local FreeCAD check opens the saved master, recomputes the native bogie, checks each of the 19 solid definitions, checks pairwise nominal overlaps and measures running-fit separations. A reversible probe changes axle spacing and the swivel bore in memory. Use `verification_bogie.json` for the exact file checksum and values. Probe edits are not saved to the delivered master.

The fit coupons have four settings ordered by pips. The brass seat plate uses 2.00, 2.05, 2.10 and 2.15 mm body bores, with matching flange diameter adjustments. The pivot plate uses 3.05, 3.10, 3.20 and 3.30 mm bores. Print in the carrier bore orientation and check one bare and one finished coupon if applying coating.

All physical printing, cup retention, pin seating, end float, paint clearance, bearing service, wheel spin, running and drag tests are **NOT RUN**.
