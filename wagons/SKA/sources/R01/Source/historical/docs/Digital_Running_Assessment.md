# BR SKA R01 digital running assessment

The geometry screen covers each combination of pair, radius and track arrangement. A candidate has clearance, buffer registration and yaw within the stated modelling margins. Physical trials are **NOT RUN**.

## Nominal geometry screen

| Radius, mm | Track | SKA–SKA | SKA–SPA | SKA–SDA |
|---:|---|---|---|---|
| 505 | Steady | Candidate | Candidate | Candidate |
| 505 | Immediate reversal | Restrict | Restrict | Restrict |
| 572 | Steady | Candidate | Candidate | Candidate |
| 572 | Immediate reversal | Restrict | Restrict | Restrict |
| 600 | Steady | Candidate | Candidate | Candidate |
| 600 | Immediate reversal | Restrict | Restrict | Restrict |
| 900 | Steady | Candidate | Candidate | Candidate |
| 900 | Immediate reversal | Candidate | Candidate | Candidate |
| 1,200 | Steady | Candidate | Candidate | Candidate |
| 1,200 | Immediate reversal | Candidate | Candidate | Candidate |

## Nominal geometry at the tight steady arc and two reverse cases

| Pair | Straight face gap, mm | 505 mm steady edge gap, mm | 505 mm reverse registration, mm | SKA / peer yaw on 505 mm reverse | 900 mm reverse registration, mm |
|---|---:|---:|---:|---:|---:|
| SKA–SKA | 6.50 | +2.51 | -1.54 | 13.42° / 13.42° | +1.78 |
| SKA–SPA | 6.50 | +2.51 | -1.54 | 13.42° / 13.42° | +1.78 |
| SKA–SDA | 6.50 | +2.51 | -1.54 | 13.42° / 13.42° | +1.78 |

Negative registration flags potential lateral buffer bypass under compression. The native SKA pocket and gauge sweep covers ±15°.

## First tested candidate radius, mm

| Pair | Head reach arrangement | Steady | Immediate reverse |
|---|---|---:|---:|
| SKA–SKA | Nominal | 505 | 900 |
| SKA–SKA | 0.25 mm shorter per coupled end | 505 | 900 |
| SKA–SKA | 1.25 mm pulling-face offset at both coupled ends | 1,200 | 1,200 |
| SKA–SPA | Nominal | 505 | 900 |
| SKA–SPA | 0.25 mm shorter per coupled end | 505 | 900 |
| SKA–SPA | 1.25 mm pulling-face offset at both coupled ends | 1,200 | 1,200 |
| SKA–SDA | Nominal | 505 | 900 |
| SKA–SDA | 0.25 mm shorter per coupled end | 505 | 900 |
| SKA–SDA | 1.25 mm pulling-face offset at both coupled ends | 1,200 | 1,200 |

## Inputs and scope

The reopened SKA measures 150.787 mm over buffers and runs on an 82.940 mm axle chord. Its model coupling gauge reaches 3.25 mm beyond each buffer plane. The released SPA and SDA use the same effective reach and yaw limits from their archived running records. The mixed pairs assume compatible heads at these reaches. Measure the installed heads, slack, yaw and heights at the bench.

The empty and loaded SKA have measured plan half-lengths of 69.490 and 69.490 mm, with respective half-widths of 16.760 and 16.760 mm. The solver uses the loaded envelope widened as necessary to cover the conservative SPA donor outline (69.490 mm half-length and 17.690 mm half-width).

The SDA R01 calculation holds each wagon on its axle chord and solves the distance between the end pivots at the specified paired pulling-face reach. The immediate reverse joins opposing arcs of equal radius with a common tangent. The movement uses 0.25 mm station increments. A 0.50 mm repeat gives the same classifications.

The calculation projects each buffer head onto the common coupling axis for longitudinal clearance and across that axis for face registration at mean buffer height. Negative registration indicates a possible sideways bypass under compression. The body calculation bounds the fixed plan with a conservative rectangle. The geometry screen requires 0.50 mm clearance and registration margins, plus travel within the model yaw limits. Loading within the fixed plan leaves the planar assessment unchanged. The same calculation covers mirror-image layouts and travel in either direction under the symmetric envelope assumptions.

Track gauge tolerance, flange guidance, curves with vertical changes, buffer cushioning, bought-head engagement, vehicle dynamics and load retention need bench or running trials.

## Reproduce

Run from the project root with Python 3.

```sh
source/run_freecad.sh source/verify_ska_running_cad.py
python3 source/verify_ska_running.py
python3 source/document_ska_running.py
```

The [full matrix](../verification/running_verification.json) gives the inputs, extrema, worst locations, classifications and method checks. The [physical trial register](../verification/physical_running_trials.csv) records the pending bench and running checks. Use the approved head reach and begin with the larger candidate radii. Record the empty and loaded tests in both directions under pull and propulsion.

The [native readback](../verification/native_running_datums.json) ties the calculation to the exact master and manifest. It checks axle positions, buffer alignment and coupling reaches. It sweeps both pockets and head gauges through ±15° in 1° steps against the assembled wagon and lift-out load.

The SKA prototype diagram gives 41 m singly and 50 m close coupled, equivalent to 538 mm and 656 mm at 1:76.2. The digital screening uses the model's axle, buffer and coupling datums.

[SKA SK003A Issue 1](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=12) · [SPA SP020A Issue 3](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=20) · [SDA SD001A Issue 1](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=10)
