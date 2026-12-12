# SEA R02 assembly and part selection

Use the retained SPA assembly guide inside the [verified R01 archive](../../integration/historical-candidates/SEA/R01/) for the shared chassis, sides, braking gear and wheelset interfaces. The SEA additions appear in the [exploded CAD view](sources/R02/Views/exploded.png).

| Build | Parts to select |
| --- | --- |
| Common wagon | The common wagon FDM and resin plates, plus separately obtained hardware. |
| Closed hood | `HoodClosed`, seven closed hoops, `EndPanelA` and `EndPanelClosedB`. |
| Retracted hood | `HoodRetracted`, eight retracted hoops and `EndPanelA`. The B loading end stays open. |
| Coil load | Six rod coils from the optional coil plate. The saddles and load stops are common wagon parts. |
| Fit trial | The FDM and resin coupon plates. The three runner and shoe pairs test nominal total clearances of 0.15, 0.30 and 0.50 mm. |

The [3MF layouts](sources/R02/Manufacture/3MF/) use one common A end panel. Print a second [A end panel](sources/R02/Manufacture/Resin/EndPanelA.stl) to make two independently interchangeable hoods. The layouts contain geometry only. Resin support positions, curing clearance and machine-specific slicing need separate preparation.

Dry-fit the runner channels along the body edges. Check their straightness, then check the hood lower edges and longitudinal stops before bonding the runners. Fit each hoop set and end panels to its own shell. Keep the complete hood removable from the wagon. The pin and socket prints are trial coupons for a separate concept.

The six coils sit on the two saddles with the load stops at the ends. Fit and remove them with the hood off. The [native fit screen](sources/R02/Verification/hood-fit.json) checks individual coil removal and each complete hood at sampled lift positions. Load restraint, physical fit after finishing and functional sliding remain outstanding.
