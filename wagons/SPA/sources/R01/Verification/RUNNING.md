# BR SPA R01 running geometry and trial record

The 3.25 mm SPA pulling-face offset clears the planar screening thresholds on 505 mm steady curvature in all four configurations. Each pairing loses lateral buffer-face registration on an immediate reversal at 505, 572 and 600 mm. The 900 and 1,200 mm immediate reversals clear the planar screen at the nominal offsets and with a 0.25 mm reduction per coupled end. All physical trials are **NOT RUN**.

## 505 mm steady arc and immediate reversal

The gap is the smallest longitudinal projection between opposing buffer-head edges on the steady arc. Registration is the least lateral projected overlap of corresponding faces during a reversal. A negative registration signals potential for one buffer to pass sideways relative to its mate under compression.

| Pairing | Straight face gap, mm | Steady edge gap, mm | Reversal registration, mm | SPA yaw on reversal | Peer yaw on reversal |
|---|---:|---:|---:|---:|---:|
| SPA–SPA | 6.50 | +2.51 | −1.54 | 13.42° | 13.42° |
| SPA–OCA T05, proxy hardware | 7.41 | +3.37 | −1.44 | 13.72° | 13.89° |
| SPA–OBA R01 | 7.41 | +3.39 | −1.48 | 13.49° | 13.56° |
| SPA–BFA R01 | 10.84 | +5.74 | −2.49 | 18.64° | 23.89° |

The SPA–BFA reversal demands more than the SPA mounting’s ±15° design target at 505, 572 and 600 mm. The shortest SPA–SPA setup uses a 1.25 mm offset per end and produces a −1.40 mm edge gap on the 505 mm arc. With the longer released offset and the 0.25 mm-per-end compression allowance the equivalent gap is +2.02 mm. Design offsets refer to the pulling face’s longitudinal distance beyond the static buffer plane. Measure the installed head before transferring the calculated result to a physical build.

## 505 to 1,200 mm at the nominal offsets

| Track arrangement | SPA–SPA | SPA–OCA T05* | SPA–OBA R01† | SPA–BFA R01 |
|---|---|---|---|---|
| 505 mm steady | Candidate | Candidate | Candidate | Candidate |
| 505 mm reversal | Restrict | Restrict | Restrict | Restrict |
| 572 mm steady | Candidate | Candidate | Candidate | Candidate |
| 572 mm reversal | Restrict | Restrict | Restrict | Restrict |
| 600 mm steady | Candidate | Candidate | Candidate | Candidate |
| 600 mm reversal | Restrict | Restrict | Restrict | Restrict |
| 900 mm steady | Candidate | Candidate | Candidate | Candidate |
| 900 mm reversal | Candidate | Candidate | Candidate | Candidate |
| 1,200 mm steady | Candidate | Candidate | Candidate | Candidate |
| 1,200 mm reversal | Candidate | Candidate | Candidate | Candidate |

*OCA T05 supplies native buffer pilots and a future M2 fixing. The comparison uses hypothetical hardware following the OBA buffer projection, head diameter and nominal pulling-face offset. The available OCA articulation remains unknown.

†OBA R01 supplies the native pivot and pocket. Its Kadee No. 20 reach follows the published nominal figure. The available swivel angle remains unknown.

At 505 mm the SPA axle chord gives 4.71° attack at each axle on the steady curve. The centre throws 1.71 mm inwards, the headstock end centre 2.94 mm outwards and the buffer-plane centre 3.91 mm outwards. The maximum-outline body envelope reaches 19.40 mm inside and 20.60 mm outside the track centre. Allow for track laying, suspension and vehicle variation when setting clearances.

The primary drawing gives full-size minimum curves of 41 m for a single wagon and 50 m for close-coupled stock, equivalent to 538 and 656 mm at exact scale. Couplers, commercial wheel profiles and track geometry change the constraints on the OO model. [British Rail Book 320 Part 4, page 20, SP020A Issue 3](http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=20)

## Calculation and evidence

The solver locates axle or bogie-pivot chords on the nominal track centreline. A second numerical solve sets the paired pivot separation from the two assumed pulling-face reaches. It records projected buffer overlap at the mean buffer-axis height, conservative longitudinal edge gaps using full face radii, rectangular body-end clearances and required pivot yaw. Reversals join opposing equal-radius arcs with a common tangent and zero straight. The solver samples movement at 0.5 mm station intervals across the join. The geometry screen uses a 0.5 mm minimum projected margin and the available published or design-target rotation limits.

The calculation assumes rigid parts, perfectly level track and ideal free pivots. The planar assessment covers lateral swept envelope, supported yaw demand and buffer interaction. Knuckle engagement, coupling spring force, compression under load, flange guidance, gradient changes, turnout geometry and model ride require hardware trials. Wheel seating, brake clearance and load location are documented separately in the release verification. This worksheet runs the same plan envelope for empty and within-outline load configurations. Wagon mass and load retention need bench and running checks.

From the project root, regenerate the figures with:

```sh
python3 source/verify_running.py --inputs source/running_inputs.json --output records/running_verification.json
```

Use a Python interpreter that imports the installed FreeCAD modules for the native dimensional and coupling sweep.

```sh
python3 source/verify_native_running.py BR_SPA_R01.FCStd records/manifest.json source/running_inputs.json records/running_native_datums.json
```

The native check ties the axle and buffer geometry, rectangular body envelope and neutral coupling reach to the reopened master. It checks both native arm endpoints and samples both swept arms with their coupling reach gauges in 1° steps.

## Physical trial sequence

| Trial | Status | Record |
|---|---|---|
| Bench wheelsets and brake clearance | NOT RUN | Measure axle pinpoint length, back-to-back and endfloat. Turn both axles freely throughout available endfloat, with the chassis and brake modules installed. |
| Bench coupler travel | NOT RUN | Gauge both coupler heads on straight level track. Measure neutral pulling-face offset, yaw each way and clearance to the headstock, buffers and hose details. Check self-centring. |
| Bench load retention | NOT RUN | Seat the removable plate load fully, verify both locators and remove the load by lifting squarely. Record any rocking, looseness or damage across refits. |
| Straight and steady curves | NOT RUN | Begin with one empty SPA, then couple SPA–SPA and each mixed pair. Trial in both directions under pull and low-speed propulsion. Repeat with the removable load seated. |
| Reverse curves | NOT RUN | Start at 1,200 mm, then assess 900 mm with the chosen heads. Record the minimum working buffer separation and alignment. Modify separation or transition geometry before attempting tighter immediate reversals. |

Record representative wheelsets, bearings, coupler heads, push or pull direction, load state, radius and transition geometry. End the trial if a wheel lifts, a buffer can slip behind its mate, the wheels contact brake detail, the coupler reaches a stop or the load shifts.
