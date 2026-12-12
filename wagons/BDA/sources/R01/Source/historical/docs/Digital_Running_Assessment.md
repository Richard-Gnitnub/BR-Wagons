# BDA R01 digital curve assessment

Saved master SHA-256 `6e4c6a419ee689b62e20d7fd31eeca04d205b7aa79e0874c131d50c48d042985`.

Physical fit, running, wheel/rail contact, buffer locking and mixed coupler operation **NOT RUN**.

The saved running geometry uses the BR BD006C Issue 1 dimensions for headstocks, centre spacing and the buffer assembly. The analysis takes the maximum fixed-body width from the saved assembly.

## Saved-solid articulation

| End | Bogie samples | Arm samples | Combined samples | Minimum bogie-to-body distance (mm) | Minimum arm-to-body distance (mm) | Minimum bogie-to-arm distance (mm) | Result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A | 59 | 29 | 75 | 0.099 | 0.200 | 2.166 | **PASS** |
| B | 59 | 29 | 75 | 0.099 | 0.200 | 2.166 | **PASS** |

The standard spreadsheet rotation controls match the independent transform on 8 of 8 tested signed controls. Enter signed yaw as a spreadsheet expression, for example `=-9.117 deg`.

The saved model uses separate body-mounted NEM-type swing arms. The native sweep copies the reopened empty-wagon solid shapes and rotates them about the saved mounting datums. The test treats positive-volume overlap as a clash, including at intentional seating surfaces. It samples finite angles. See `native-swing.json` for exact angles, margins and individual solids.

## Steady curves and reversals

The planar solver uses rail-centreline wheelset chords for both bogies and a fixed connector between the two coupling-arm pivots. It covers a constant radius and reverse curves with 0, 50 and 168 mm of straight track between opposite curves.

| Radius (mm) | BDA bogie yaw (°) | Body midpoint inward (mm) | Headstock centre outward (mm) | Buffer plane centre outward (mm) | Maximum sampled body lateral extent (mm) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 505 | 9.117 | 6.517 | 4.217 | 5.654 | 23.892 |
| 572 | 8.041 | 5.745 | 3.726 | 4.998 | 23.121 |
| 600 | 7.664 | 5.475 | 3.553 | 4.766 | 22.850 |
| 900 | 5.100 | 3.640 | 2.373 | 3.185 | 21.016 |
| 1200 | 3.823 | 2.728 | 1.781 | 2.390 | 20.103 |

The lateral extent includes the widest saved fixed detail as a conservative rectangle along the body. It is measured from the track centreline, so it includes the space over the rails.

## Mixed coupling and projected buffer gaps

The table gives the nominal No.17 installation. The model pocket mouths sit 0.476 mm ahead of the BDA buffer faces. The nominal straight gaps are 15.172 mm for BDA–BDA, 10.755 mm for BDA–BAA and 14.696 mm for BDA–BBA. Clearance uses the smaller of the two side gaps at every sampled station. The gap and lateral-registration margin is 0.25 mm. Negative projected lateral registration means the matched buffer faces move apart laterally.

| 505 mm route | Pair | Minimum axial edge gap (mm) | Minimum lateral registration (mm) | Max arm yaw BDA / mate (°) | Arm range | Bogie range |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Steady curve | BDA / BDA | 8.911 | 5.834 | 13.40 / 13.40 | PASS | PASS |
| Steady curve | BDA / BAA | 5.211 | 4.569 | 16.37 / 7.21 | PASS | PASS |
| Steady curve | BDA / BBA | 8.575 | 5.351 | 14.02 / 12.43 | PASS | REVIEW |
| Reverse, 0 mm straight | BDA / BDA | 8.985 | -5.525 | 31.41 / 31.41 | PASS | PASS |
| Reverse, 0 mm straight | BDA / BAA | 5.211 | -4.549 | 28.57 / 25.39 | PASS | PASS |
| Reverse, 0 mm straight | BDA / BBA | 8.611 | -6.005 | 29.26 / 28.54 | REVIEW | REVIEW |
| Reverse, 50 mm straight | BDA / BDA | 8.948 | -4.783 | 29.05 / 29.05 | PASS | PASS |
| Reverse, 50 mm straight | BDA / BAA | 5.211 | -3.662 | 26.30 / 23.02 | PASS | PASS |
| Reverse, 50 mm straight | BDA / BBA | 8.593 | -5.253 | 27.18 / 26.45 | REVIEW | REVIEW |
| Reverse, 168 mm straight | BDA / BDA | 8.948 | -0.316 | 22.47 / 22.47 | PASS | PASS |
| Reverse, 168 mm straight | BDA / BAA | 5.211 | -0.112 | 22.43 / 16.39 | PASS | PASS |
| Reverse, 168 mm straight | BDA / BBA | 8.593 | -0.600 | 21.63 / 20.56 | REVIEW | REVIEW |

The analysis used 19,950 paired placements across 300 cases. The shortest sampled axial edge gap was 3.746 mm, including the equivalent 1.5 mm shortening of paired reach. The axial and edge-lock projection screens cleared every sampled placement. Some reverse curves lost lateral registration despite retaining axial clearance. That warrants observation during physical push-and-pull runs.

The BBA evidence covers ±7° bogie yaw and ±15° coupling-arm yaw. BBA’s verified bogie range falls short of its ideal requirement at 505 and 572 mm. Several mixed reverse-curve cases also exceed its verified coupling-arm range. Keep those mixed workings open until tested.

The release records contain the 572, 600, 900 and 1,200 mm cases, both mixed wagon orders and the reach sensitivity runs. At nominal reach the 900 mm reverse with a 168 mm straight clears all reported margins and articulation checks. The 1,200 mm cases also clear these nominal checks. The detailed records identify the donor records and track products.

Sources for track and coupling geometry are the Hornby R609/R8262/R600 manufacturer dimensions and Kadee No.17 product reach. Check actual shank seating, coupled reach, compression, centring, kinematic play and trip-pin clearance before using the numerical gap as an operating setting.

Use `Physical_Running_Trial.md` to log the on-track work.

[BR Book 320 Part 1, BD006C Issue 1, sheet 92](http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part1Issue.pdf#page=92)
