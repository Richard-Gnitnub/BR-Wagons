# BR SDA R01 digital running assessment

The geometry screen covers each combination of pair, radius and track arrangement. A candidate has clearance, buffer registration and yaw within the stated modelling margins. Physical trials are **NOT RUN**.

## Nominal geometry screen

| Radius, mm | Track | SDA–SDA | SDA–SPA | SDA–BDA |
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

| Pair | Straight face gap, mm | 505 mm steady edge gap, mm | 505 mm reverse registration, mm | SDA / peer yaw on 505 mm reverse | 900 mm reverse registration, mm |
|---|---:|---:|---:|---:|---:|
| SDA–SDA | 6.50 | +2.51 | -1.54 | 13.42° / 13.42° | +1.78 |
| SDA–SPA | 6.50 | +2.51 | -1.54 | 13.42° / 13.42° | +1.78 |
| SDA–BDA | 10.84 | +5.74 | -2.49 | 18.64° / 23.89° | +1.34 |

Negative registration flags potential lateral buffer bypass under compression. The SDA's travel target is ±15°.

## First tested candidate radius, mm

| Pair | Head reach arrangement | Steady | Immediate reverse |
|---|---|---:|---:|
| SDA–SDA | Nominal | 505 | 900 |
| SDA–SDA | 0.25 mm shorter per coupled end | 505 | 900 |
| SDA–SDA | 1.25 mm pulling-face offset at SDA and SPA ends | 1,200 | 1,200 |
| SDA–SPA | Nominal | 505 | 900 |
| SDA–SPA | 0.25 mm shorter per coupled end | 505 | 900 |
| SDA–SPA | 1.25 mm pulling-face offset at SDA and SPA ends | 1,200 | 1,200 |
| SDA–BDA | Nominal | 505 | 900 |
| SDA–BDA | 0.25 mm shorter per coupled end | 505 | 900 |
| SDA–BDA | 1.25 mm pulling-face offset at SDA and SPA ends | 505 | 900 |

## Inputs and scope

The SPA-derived chassis runs on an 82.940 mm axle chord. SDA and SPA use a released coupling gauge reach of 3.25 mm beyond the buffer plane per end and ±15° pivot travel. The BDA runs on 160.000 mm bogie centres, with 23.622 mm axle spacing per bogie. Its archived native release gives ±35° coupling travel and ±12° bogie travel. The 111.30 mm BDA pocket-mouth datum plus the 7.11 mm nominal No. 17 head reach produce a 7.586 mm pulling-face offset beyond its buffer plane. The mixed pair assumes compatible physical heads at those effective reaches. Measure the installed reaches, travel and head heights before a running trial.

The calculation holds each rigid wagon on its axle or bogie-pivot chord. It solves the distance between the end pivots using the assumed paired pulling-face reach. The immediate reverse joins two opposing arcs of equal radius with a common tangent and no intervening straight. The report samples this movement at 0.25 mm station increments. A separate 0.50 mm sample yields the same classifications.

The calculation projects each buffer head onto the common coupling axis for longitudinal clearance and across that axis for face registration at mean buffer height. Negative registration indicates a possible sideways bypass under compression. The body calculation bounds the fixed plan with a conservative rectangle. The geometry screen requires 0.50 mm clearance and registration margins, plus travel within the model yaw limits. Loading within the fixed plan leaves the planar assessment unchanged. The same calculation covers mirror-image layouts and travel in either direction under the symmetric envelope assumptions.

BDA bogie pivots follow the track centreline in the model. This approximates the actual bogie chord midpoint by up to 0.139 mm at 505 mm. The BDA pivot yaw uses the 23.622 mm axle chord independently of this approximation. Track gauge tolerance, flange guidance, curves with vertical changes, buffer cushioning, bought-head engagement, vehicle dynamics and load retention need bench or running trials.

## Reproduce

Run from the project root with Python 3.

```sh
python3 source/verify_sda_running.py
source/run_freecad.sh source/verify_sda_running_cad.py
python3 source/document_sda_running.py
```

The [full matrix](../verification/running_verification.json) gives the inputs, extrema, worst locations, classifications and method checks. The [physical trial register](../verification/physical_running_trials.csv) records the pending bench and running checks. Use the approved head reach and begin with the larger candidate radii. Record the empty and loaded tests in both directions under pull and propulsion.

The [native readback](../verification/native_running_datums.json) ties the calculation to the exact master. It checks the buffer planes, axle span and coupling reaches. It checks both pocket and gauge sweeps through ±15° against the fixed geometry and the optional load.

The original SDA diagram specifies 41 m singly and 50 m close-coupled on the full-size railway, equivalent to roughly 538 mm and 656 mm at 1:76.2. The model calculations use the OO head and pivot allowances above. [SDA SD001A Issue 1](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=10) · [SPA SP020A Issue 3](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=20) · [BDA BD006C Issue 1](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part1Issue.pdf#page=92)
