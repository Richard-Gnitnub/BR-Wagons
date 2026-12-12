# Running geometry and fitting

Physical printing, wheel profile, shank retention, coupling and running remain **NOT RUN**. Measurements apply to the specified digital configurations.

## Track and isolated BAA

The third-radius case uses Hornby R609, an OO `505 mm` radius and nominal `45°` arc. The reverse track uses tangent opposite arcs, with optional straight lengths of 50, 100 and 168 mm between them. Hornby R600 supplies a physical 168 mm straight to try. The calculations use rail-centre geometry and exact chord lengths between nominal axle and pivot datums.

[Hornby R609](https://uk.hornby.com/products/double-curve-3rd-radius-r609) · [Hornby R600](https://uk.hornby.com/products/straight-track-r600)

| Radius | Bogie yaw | Inside throw at centre | Outward throw at buffer plane | Outer corner envelope from track centre |
| ---: | ---: | ---: | ---: | ---: |
| 505 mm | 5.969° | 2.907 mm | 4.546 mm | 19.431 mm |
| 600 mm | 5.020° | 2.445 mm | 3.831 mm | 18.947 mm |
| 900 mm | 3.344° | 1.628 mm | 2.558 mm | 18.064 mm |
| 1200 mm | 2.507° | 1.221 mm | 1.920 mm | 17.610 mm |

## Two-vehicle running screen

The BAA reach calculation uses **13.50 mm** from the arm pivot to the nominal coupling pulling face. The BBA comparison uses its measured pivot location and a conditional short Kadee No.17 installation. The current setting uses the manufacturer’s published 7.11 mm shoulder-to-pulling-face length and assumes that the shoulder seats at the nominal pocket mouth. Both seats and the resulting gaps need checking with actual hardware. The VBA 200586 R01 reference provides buffer geometry for prescribed-gap cases. Its native representation lacks a working NEM socket.

[Kadee No.17](https://kadee.com/17-ho-scale-nem-362-european-style-couplers-short-7-11mm-280-inch-932) · [MOROP NEM 362](https://www.morop.eu/images/NEM_register/NEM_E/nem362_en_2004.pdf)

| Pair | Radius | Constant arc buffer | Immediate reverse buffer | Reverse with 100 mm straight | Reverse with 168 mm straight | Constant arc coupling yaw |
| --- | ---: | --- | --- | --- | --- | --- |
| BAA / BAA | 505 mm | PASS | FAIL | PASS | PASS | PASS |
| BAA / BBA | 505 mm | PASS | FAIL | FAIL | FAIL | FAIL |
| BAA / BAA | 600 mm | PASS | FAIL | PASS | PASS | PASS |
| BAA / BBA | 600 mm | PASS | FAIL | FAIL | PASS | PASS |
| BAA / BAA | 900 mm | PASS | PASS | PASS | PASS | PASS |
| BAA / BBA | 900 mm | PASS | FAIL | PASS | PASS | PASS |
| BAA / BAA | 1200 mm | PASS | PASS | PASS | PASS | PASS |
| BAA / BBA | 1200 mm | PASS | PASS | PASS | PASS | PASS |

The table gives the projected buffer criteria. Each PASS requires at least 0.25 mm separation longitudinally and at least 0.25 mm corresponding face overlap laterally at every sampled phase. A negative lateral overlap flags a potential for the faces to pass one another under compression. The comparison uses the BBA tests’ ±7° bogie and ±15° arm envelopes. The complete CSV records the bogie and coupling status independently for each curve and reach, including BAA paired with VBA.

Reverse cases use samples 5 mm apart. The straight between reverse arcs can help the pair retain buffer overlap. Track twist, actual coupling head shape, wheel/rail contact forces, buffer spring movement, flange conicity and transient loading lie outside the calculation.

## Saved-native motion and servicing

Exact saved geometry sweep **PASS** across 180 passing and 0 failing angle states. The report records the part pairs, clearance or overlap volume and native master SHA-256. Positive-volume overlaps are failures. The support seating surfaces are omitted only when selecting the smallest free gap.

| Interface | Digital result |
| --- | --- |
| Bogie to body from −8° to +8° | PASS, 0.100 mm minimum across 82 states (fbt6 bolster / pivot shoulder b) |
| Coupling arm from −30° to +30° | PASS, 0.030 mm minimum across 50 states (swing arm a / coupler screw a) |
| Combined bogie and coupling arm | PASS, 0.139 mm minimum across 48 states (fbt6 brake transom and actuator / swing arm a) |
| Stationary disc to axle minimum | PASS, 0.550 mm minimum across 8 instances |
| Etched mesh underside to ladder core | PASS, 1.200 mm minimum across 44 instances |
| pivot screw a access, Ø3 mm approach | PASS, 0.910 mm closest separation from non-target geometry |
| coupler screw a access, Ø3 mm approach | PASS, 0.120 mm closest separation from non-target geometry |
| pivot screw b access, Ø3 mm approach | PASS, 0.910 mm closest separation from non-target geometry |
| coupler screw b access, Ø3 mm approach | PASS, 0.120 mm closest separation from non-target geometry |

The axial wheel face to disc allowance is nominally 0.65 mm. The measured minimum can be smaller across the axle and disc bore. The etched mesh rests on dedicated ledges. The mesh gap measures its clearance to the ladder core below. Keep paint and cured resin flash off the shoulder, socket and retaining faces. The smallest coupler fitting clearance needs particular attention in the hardware trial.

## Design changes from the running checks

The BBA record identifies about 0.007 mm between its mesh and core. The BAA places etched tiles on separate ledges with more clearance to the frame beneath. The mesh fit coupon tests 0.10, 0.15 and 0.20 mm per edge.

The first BAA configuration put the swing pivot too close to the bogie transom. The current configuration moves the pivot outboard and uses a chamfered pocket, a dogleg train pipe and local transom relief. The final arm and hose stations reflect the swept native checks. The selected head remains a fit-trial candidate.

## Replay

From the package root, run the analytical screen with Python 3.10 or later. The second command needs a FreeCAD Python environment. The first command writes the scenario summary and individual samples. The second produces a checksum-bound saved-solid report.

```sh
python3 source/running.py --inputs records/running_inputs.json --output records
python3 source/verify_native_running.py --master native/BR_BAA_R01.FCStd --config records/native_running_config.json --report records/native_running.json
```
