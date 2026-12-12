# BR BBA R01 donor compatibility

The delivered BBA archive and standalone native master matched their published SHA-256 checksums before and after inspection. FreeCAD 1.1.4 opened a scratch copy of the original model. It contained 1,441 native objects and its inventory listed 108 definitions. Eight selected structural and bogie features returned valid BReps. Measured parameters and checksum comparisons are in `donor_verification.json`.

| BAA components | Classification | Basis |
|---|---|---|
| Four Dapol wheelsets and eight MU23 cups | Reused unchanged | Same bought part references and nominal primitive envelopes, rebuilt from equivalent native features. BR WOSS 612/10 Table 6-1 gives the same 953 mm new P5 wheel tread diameter for BAA/BAB and BBA. 953 mm scales to 12.507 mm. The CAD uses the Dapol 12.5 mm tread, 14.4 mm back-to-back and 26.0 mm pinpoint length. MU23 nominal dimensions carry the same unmeasured cone/length assumptions as the BBA. |
| FBT6 bolster, bearing carriers, carrier fixings and model pivot support | Modified | Retained the removable load-bearing/independent cosmetic separation and 3 mm shoulder/3.2 mm bogie bore convention. Changed crosshead and carrier envelopes to suit BAA seating at Z13.9, with lateral adjustment and 2.16 mm trial bearing bores. BBA seating was Z14.8. |
| FBT6 sideframes, axleboxes, coils, brake transom, handwheels and shaft | New | New FBT6-family reconstruction. The BBA source describes its own parts as FBT6A and leaves its pocket section unresolved. BAA detail dimensions, manufacturing webs and local actuator fit need qualification against close photographic or works evidence. |
| Bogie disc and caliper sets | Modified | Retains the stationary cosmetic disc principle and separately bought running wheels. New native geometry and 0.65 mm provisional axial clearance at each wheel face, up from 0.45 mm on BBA. |
| BAA main ladder, solebars, decks, ends and securing details | New | The 40 ft BA002A structure, metric pivot centres and carbody equipment do not use BBA physical geometry. Reinforced open structure, separated deck inserts and accessible joints reuse construction principles. |
| Buffers and drawgear appearance | New | BAA interface dimensions and selected-vehicle appearance control local geometry. Retain independently replaceable mount practice. |
| Coupler mounting and inspection | Modified | Read the BBA native envelope and its reverse-curve records. Use the separately tested BAA swing mount, updated position and BAA+BBA comparison. The BBA recorded adverse conservative loss of projected buffer overlap in several immediate reverse-curve cases. Its sweep status does not transfer to the BAA. |
| Mesh seating and fit coupons | Modified | Use a specific BAA relief and multiple fit trials. BBA's approximately 0.00735 mm nominal mesh-to-core vertical separation is an adverse tolerance reference. |

BR Wagon Overhaul and Servicing Specifications, WOSS 612/10 Issue 2, Table 6-1. https://preserved.railcar.co.uk/documentation/woss/woss-612-10-2.pdf

LTSV BAA and BBA family histories. https://www.ltsv.com/rd/profile_detail.php?id=32 and https://www.ltsv.com/w_profile_001.php
