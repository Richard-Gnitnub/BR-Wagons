# BDA R01 donor audit

The BDA R01 release represents lever-braked BD006C 950423 at Kensington Olympia on 2 May 1987. The BFA uses that native engineering architecture. Its prototype treatment has a separate evidence register. The supplied BDA archive, extracted source and native master agree byte-for-byte for the files checked.

| Input | SHA-256 |
| --- | --- |
| BR BDA R01 native master | `6e4c6a419ee689b62e20d7fd31eeca04d205b7aa79e0874c131d50c48d042985` |
| BR BDA R01 complete project archive | `bded19570099eaec49b3bb904bfb9ce5e9ad088431f9e9e4770bd743c77f251d` |
| BR BAA R01 running reference native master | `958a3f0dc5a43e277e0065cab4537003a6103d636f80868f4f08672a17d09bac` |
| BR BBA R01 running reference native master | `dd1ba7d49fc42bbd40e1fe0bda1c61d8c1cb1662269263206383cc319cba8995` |

FreeCAD 1.1.4 and OCCT 7.8.1 reopened and recomputed 802 native objects. The audit checked 53 component definitions for valid, positive-volume solids and verified the 107 assembled links were populated. Changing deck groove depth from 0.21 to 0.26 mm reduced the central panel volume from 2,645.619 to 2,639.790 mm³. Resetting the control restored its original volume within 0.000001 mm³. The probe ran only in memory. Native master SHA-256 agreed before and after.

## Drawings and native dimensions

The original BR BF002A Issue 2 drawing names Shildon lot 3925, BFA-S and design sheet W1545. It confirms the key dimensions shared with BD006C. Its side elevation shows the original trussed silhouette and separately documents the changed four-bolster arrangement. It cites general arrangement drawing B1-A0-8600649.

| Datum | BD006C Issue 1 and BF002A Issue 2 | Native BDA readback at OO, mm |
| --- | --- | --- |
| Headstock face spacing | 52 ft nominal. Diagram rounds to 15,850 mm | 208.000 |
| Bogie centres | 40 ft or 12,192 mm | 160.000 |
| Buffer face spacing | 16,890 mm nominal, with 520 mm projection at each end | 221.648 |
| Hydraulic buffer head diameter | 457 mm | 5.997 |
| Buffer transverse pitch | 1,714 mm | 22.493 |
| Buffer centre above rail | 1,060 mm | 13.911 |
| Deck top above rail | 1,258 mm | 16.509 |
| Y25 wheelbase | 1,800 mm | 23.622 |

Headstock length uses the 52 ft imperial structural datum. It is 0.005 mm below the drawing's rounded metric value at OO scale. Separate fastener heads extend to 104.31 mm from wagon centre. Readback uses the geometry of the native features and linked occurrences. The complete values and 53 component bounds are in [donor_audit.json](donor_audit.json).

The BF002A native readback confirms four bolster centres at X −83.661, −27.887, +27.887 and +83.661 mm. All four top faces measure 21.339 mm above rail. All eight stanchions reach 31.995 mm. Centre stanchion pitch measures 21.654 mm and the inner stub faces are 18.661 mm apart. Each end offset measures 20.339 mm with the exact 52 ft baseline.

## CAD disposition

The saved BFA comparison checks stock component signatures and neutral buffer, bogie and coupling-arm placements. The signature compares solid count, positive volume and six bounding datums. The exact BFA master fingerprint and full disposition list are recorded in the JSON audit.

| BDA feature | BFA disposition | Evidence and limitation |
| --- | --- | --- |
| Structural spine, solebars and paired open trusses | Reuse native BDA source geometry. Maintain 208 mm headstocks and 160 mm bogie centres | BF002A Issue 2 confirms major dimensions and side silhouette. The CAD includes local OO swing relief on the truss and fittings |
| Three planked deck panels | Reuse the nominal 16.509 mm rail-to-floor datum, panel split and plank treatment. Cut hidden pockets for the conversion parts | BF002A confirms floor elevation. Surface material and plank pattern follow the donor interpretation. The panel split and pockets serve model assembly |
| Round hydraulic buffers, drawhooks, lamp irons and air equipment | Carry over BD006C end geometry | BF002A specifies 457 mm hydraulic buffer heads and BR screw coupling. Individual decorative fittings and fine contours follow donor evidence |
| Same-end opposed handbrake levers, air cylinder and reservoir | Reuse the native lever-brake treatment | BF002A specifies air, block and hand-lever brakes. Individual linkage shapes and concealed routes follow donor evidence |
| Y25 wheelsets and carrier interfaces | Reuse the native fabricated sideframes, clasp gear, 23.622 mm axlebase and accessible carrier arrangement | BF002A Issue 2 specifies Y25CS primary-coil suspension, 920 mm wheels, 2,000 mm journal centres and 130 mm roller journals. BR WOSS 612/10 gives a 920 mm new P5 tread in October 1988. RAIB documents Y25 tread brakes on 950544 in 2011. Commercial wheel proxies and brass cup cone geometry remain nominal |
| Body-mounted NEM swing arm | Carry over the independent body-mounted swing mechanism and recheck as BFA | The 8.50 mm socket-top datum, 0.50 mm pivot ahead of headstock and 7.30 mm pocket mouth offset are model engineering choices |
| Six timber bolsters and interchangeable stakes | Replace with four level BF002A bolsters and relocated stanchions | BF002A gives three 4,250 mm gaps, 1,550 mm end offsets, 1,650 mm stanchion pitch and 1,422 mm between inner stub faces. The drawing identifies welded stubs on the four centre stanchions. Cross-section and hidden socket detail remain inferred |
| Twelve staggered donor winches | Retain the native winch definition and use placements estimated from the BF002A side elevation | BF002A Issue 2 explicitly specifies twelve load-tensioning winches. The exact individual longitudinal offsets and far-side staggering remain estimates |
| BDA channel-steel load | Replace with a removable steel-bar load and separate restraint treatment | Period class traffic and comparative practice inform the BFA load. Restraint geometry is an interpretation pending wagon-specific loading evidence |
| Wheelset and coupler hardware | Carry over trial candidates and service interfaces | Alan Gibson 4002 12 mm tread on 26 mm pinpoint axles, 3SMR MU23 cups, 3.00 mm shoulder into 3.20 mm bore and 0.15 mm nominal axial play. Measure paint clearance and end float before committing hardware |

The BDA release reported 0.099 mm minimum sampled wheel-to-truss distance near 3° yaw. This is a tight donor fit and only a prior running reference. Read the BFA running report for the new assembly. The cup-seat and pivot fits, carrier service, on-track operation and printing remain **NOT RUN**.

[BR Book 320 Part 1, BF002A Issue 2, Dugdale scan page 35](http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part01Dugdale01_Issue.pdf#page=35) · [BR Book 320 Part 1, BD006C Issue 1, scan page 92](http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part1Issue.pdf#page=92) · [BR WOSS 612/10 Issue 2, printed pages 37 and 41](https://preserved.railcar.co.uk/documentation/woss/woss-612-10-2.pdf) · [LTSV Profile 25](https://www.ltsv.com/downloads/w_profile_025.pdf) · [Paul Bartlett's lever-brake gallery](https://paulbartlett.zenfolio.com/bdalever) · [RAIB bulletin 03/2011](https://assets.publishing.service.gov.uk/media/547c8fe340f0b60241000171/110824_B032011_Dalchalm.pdf)
