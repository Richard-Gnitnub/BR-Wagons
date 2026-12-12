# BR BFA R01 running assessment

Swept FreeCAD geometry SHA-256 `8ff3c45d46ef91a9e9888b7084d8a3561fa53ca05418542beac2c178bdcaf334`. The released master `5ecf07a3c11c9a6173892ada3165236886843ba407c46bdbcd27144a3f43169b` preserves every non-GUI member byte-for-byte. See `records/presentation-equivalence.json`.

Saved-solid sweep **PASS**. Physical printing, fitting, operation and wheel–rail contact **NOT RUN**.

## Solid sweep

Angles rotate copies of reopened assembly solids about the native pivot datums. The check compares exact common volume after rejecting distant bounding boxes. It keeps seating interfaces in the interference check and omits those contacts from the reported free separation.

| End | Bogie states | Arm states | Combined states | Closest bogie to fixed body or arm (mm) | Closest wheel to truss (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 59 | 29 | 75 | 0.099 | 0.099 |
| B | 59 | 29 | 75 | 0.099 | 0.099 |

The smallest wheel-to-truss separation is 0.099 mm at -3.000° between `Assembled_y25_wheelset_a_2` and `Assembled_inner_truss_half_handed_2`. Actual wheel profile and finish can consume the available separation.

18/18 nominal screw access gauges clear the assembly. The smallest separation is 1.100 mm. The gauges approach the bogie retaining screw and both carrier screws from below at zero yaw and both 505 mm yaw limits. Lift the wagon off the track and check access with the purchased screws, washers and actual driver.

8/8 native spreadsheet yaw edits match independent solid rotation. Enter signed yaw as a spreadsheet expression, for example `=-3 deg`.

The wheel-to-truss pivot-play spot check reports **PASS** across 32 translations at the limiting yaw. Minimum separation is 0.099 mm under the nominal radial and axial clearance. Wheel profile, paint and vertical fit still need checking on the bench.

The removable load stays within the body rectangle in plan. Its bounding box is 7.709 mm above the moving parts. Yaw about the vertical axis preserves this separation. The top of the removable load is 27.709 mm above rail.

## Curve envelopes

| Radius (mm) | Bogie yaw (°) | Body centre inward (mm) | Headstock centre outward (mm) | Buffer plane outward (mm) | Maximum side from track centre (mm) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 505 | 9.117 | 6.517 | 4.217 | 5.654 | 23.892 |
| 572 | 8.041 | 5.745 | 3.726 | 4.998 | 23.121 |
| 600 | 7.664 | 5.475 | 3.553 | 4.766 | 22.850 |
| 900 | 5.100 | 3.640 | 2.373 | 3.185 | 21.016 |
| 1200 | 3.823 | 2.728 | 1.781 | 2.390 | 20.103 |

The side estimate uses a rectangle with the widest fixed detail and the headstock length. Assess adjacent vehicles, buildings and platforms against the full running envelope.

BR states minimum prototype curves of 50 m singly and 60 m close-coupled, equivalent to 656.17 and 787.40 mm at 1:76.2. These values describe the full-size BR screw-coupled vehicle. The model uses an independent swing coupling and has its own 505 mm assessment. [BF002A Issue 2, page 35](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part01Dugdale01_Issue.pdf#page=35)

## Mixed pair results

The solver sampled 27,930 paired placements across 420 cases. It includes both orders of each mixed pair, constant curves at 505, 572, 600, 900, 1200 mm, and reverse curves at each radius with 0, 50 and 168 mm of straight track between arcs.

The nominal trial uses a rigid connector between the two coupling pivots. The solver also varies total reach by −1.5 and +1.5 mm and models prescribed 4 and 6 mm face gaps in a separate sensitivity calculation. Kadee specifies 7.11 mm for its No. 17 coupling. Effective reach depends on installed seating and coupling-head motion. [Kadee No. 17](https://kadee.com/17-ho-scale-nem-362-european-style-couplers-short-7-11mm-280-inch-932)

| 505 mm route | Pair | Minimum axial edge gap (mm) | Minimum lateral registration (mm) | Maximum arm yaw, BFA / mate (°) | Arm range | Bogie range |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Constant | BFA / BFA | 8.911 | 5.834 | 13.40 / 13.40 | PASS | PASS |
| Constant | BFA / BDA | 8.911 | 5.834 | 13.40 / 13.40 | PASS | PASS |
| Constant | BFA / BAA | 5.211 | 4.569 | 16.37 / 7.21 | PASS | PASS |
| Constant | BFA / BBA | 8.575 | 5.351 | 14.02 / 12.43 | PASS | REVIEW |
| Immediate reversal | BFA / BFA | 8.985 | -5.525 | 31.41 / 31.41 | PASS | PASS |
| Immediate reversal | BFA / BDA | 8.985 | -5.525 | 31.41 / 31.41 | PASS | PASS |
| Immediate reversal | BFA / BAA | 5.211 | -4.549 | 28.57 / 25.39 | PASS | PASS |
| Immediate reversal | BFA / BBA | 8.611 | -6.005 | 29.26 / 28.54 | REVIEW | REVIEW |

Each radius includes 28 nominal cases across four route shapes and seven ordered pairs.

| Radius (mm) | Minimum nominal axial gap (mm) | Lateral or axial registration reviews | Arm-range reviews | Bogie-range reviews |
| ---: | ---: | ---: | ---: | ---: |
| 505 | 5.211 | 21 | 6 | 8 |
| 572 | 5.820 | 16 | 6 | 8 |
| 600 | 6.037 | 14 | 6 | 0 |
| 900 | 7.551 | 12 | 2 | 0 |
| 1200 | 8.331 | 0 | 0 | 0 |

Minimum projected axial gap over the complete nominal and reach-offset matrix is 3.746 mm. Minimum projected vertical registration is 5.920 mm on level track. 7 of 7 ordered pairings lose lateral buffer registration on the immediate 505 mm reversal.

The 505 mm 4 and 6 mm gap sensitivity checks flag 24 potential contact cases. See the prescribed-face-gap records for the routes and wagon orders.

The BBA donor has verified ±7° bogie and ±15° coupling-arm ranges. The 505 mm steady BFA–BBA pair exceeds its bogie envelope. The 505 mm immediate reversal also exceeds its coupling-arm envelope. Treat these mixed workings as unverified pending physical trials or a running-interface change.

Buffer separation and projected registration describe different conditions. Negative lateral registration means the projected faces pass to either side of one another. Positive axial gaps in these scenarios leave scope for coupler compression, vertical motion, or derailment to change the actual result. The planar model omits these effects and uses finite samples.

Hornby specifies 505 mm for third radius and 572 mm for fourth radius. The remaining radii are plain-track planning cases. [Hornby R609](https://uk.hornby.com/products/double-curve-3rd-radius-r609) · [Hornby R8262](https://uk.hornby.com/products/double-curve-4th-radius-r8262)

## Physical trial record

Use `records/physical-running-trials.csv` to record profiles, coupling stock, direction, push and pull, empty and loaded operation, and fouling or uncoupling. Start with the wheel-to-truss and bogie-pivot coupon checks. Verify the actual unloaded and loaded buffer height on straight level track. Hand-propel each pair at low speed before any powered trial.

## Reproduce the checks

Run these commands from the project directory using the saved master you want to assess.

```sh
bash source/run_freecad.sh source/verify_native_swing.py \
  --master native/BR_BFA_R01.FCStd --manifest records/native-manifest.json \
  --config records/native-swing-config.json --report records/native-swing.json
bash source/run_freecad.sh source/verify_pivot_play.py
python3 source/running_geometry.py --native-master native/BR_BFA_R01.FCStd \
  --native-sweep records/native-swing.json --output records
python3 source/summarise_running.py
```
