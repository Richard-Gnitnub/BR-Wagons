# VBB R02 — chassis and end-equipment fidelity audit

## Scope and basis

This review compares the R01 native definitions with BR production diagram VB003K (lot 3726) and three actual photographs already obtained for the project. It is a prototype-fidelity review, not a repeat of the completed R01 digital validation. R01 remains unchanged. Accepted functional floor, bearing, screw and buffer-peg interfaces remain unchanged in R02.

The production diagram specifies AIR BLOCK / HAND LEVER, FAT 4 U.I.C. suspension, BR screw couplings, hydraulic buffers with 457 mm heads, 952 mm wheels and 140 mm roller-bearing journals. VB003K explicitly records the later VBA state: using this lot-3726 configuration for the selected original VBB condition assumes historical carry-over, because no dated original-VBB production GA or clear period brake photograph has been obtained in this sub-audit. The older 1/257 illustration describes experimental lot 3696 and cannot supply a production disc-brake arrangement or certify the production spring leaf count.

Evidence used:

- **D1 — BR VB003K**, lot 3726, page 39 of the hosted document: <http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf>. Local working image: `research_vbb/VB003K.png`.
- **P1 — VBA 200260**, Westbury, 30 October 2006, Martyn Read archive: <https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VBA-vans/i-chwkp8c/A>. Best near-broadside handbrake evidence; opposite end of the vehicle is visible.
- **P2 — VBA 200280**, Tom Smith photograph hosted in Martyn Read's archive: <https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VBA-vans/i-hBWLRPJ/A>. Best visible near-end fasteners, buffer bodies and suspension/axlebox form.
- **P3 — VBA 200292**, Bescot, 22 February 2004: <https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VBA-vans/i-JtTbwP4/A>. Confirms an inboard handbrake-guide variant; lower gear is partly obscured by the road barrier.

These are later VBA photographs. They establish visible common construction but do not independently establish original VBB through-vacuum routing, both sides of one vehicle, every hidden fitting or a definitive original-period condition. This sub-audit has not independently viewed the requested Bartlett gallery photographs.

## Consequential findings and implemented changes

| Item | R01 finding | R02 decision | Evidence and limitation |
|---|---|---|---|
| Handbrake direction | Source used `direction=side`, whereas the body's outside-view rightwards direction is `-side`. Both grips therefore extended left in outside views. | Correct direction convention; grips extend right when viewed from outside. | All three actual photos show rightward grips. This correction follows the explicit body coordinate convention, rather than a rendering impression. |
| Handbrake extent and position | A 22 mm lever occupied roughly ±11 mm about the wagon centre. | Select P1's visible condition: local outside-view pivot u=+16 mm, guide u=+52 mm and grip end u=+58 mm; 42 mm pivot-to-grip extent. Cranked profile replaces the straight short stub. | Planar rectification, calibrated to 6325/76.2 mm wheelbase. Estimated gross-position uncertainty ±1.5–2 mm. P2/P3 differ; see the variation section. |
| Handbrake keeper and attachment | Plain short keeper; the outboard foot had nearly edge-only contact with the floor. | Longer keeper, ten indicative Ø0.24 mm pin holes, and two small hidden glue lands meeting the solebar outer web. | Presence of a perforated keeper is visible in P1; exact hole count, Ø0.24 mm, 0.4 mm plate thickness and glue lands are modelling decisions. The lands do not change the floor or bearing interface. |
| Independent side controls | Both levers were generated from one length and one mirrored rule. | Separate `HandbrakePivotL/R`, `HandbrakeGuideL/R` and `HandbrakeLengthL/R` aliases. | L uses P1's chosen condition. R remains an explicitly inferred rotational counterpart. No claim that both sides of one photographed wagon were verified. |
| Axlebox front | Flat circular lid on a rectangular housing read as a simple disc. | Native spherical cap of 0.35 mm rise on the existing shoulder; central plug retained. | P2 clearly shows a projecting rounded front. The casting section and cap rise are estimates; the rear housing and all functional clearances remain unchanged. |
| Buffer body bulk | Ø3.0 mm barrel and Ø3.34 mm collar were visually heavy. | Ø2.5 mm barrel and Ø2.7 mm collar, with named aliases. | P2 barrel heights about 38–40 px against 92–107 px head heights give a raw Ø2.2–2.5 mm estimate using the known 457 mm head. Plane separation/perspective prevents an exact diameter. Choosing Ø2.5 allows for that uncertainty. |
| Buffer principal dimensions | Head diameter, centres, height and projection already follow D1. | Preserve them, and preserve the locating peg and seat. | No change to the production drawing datums or accepted interfaces. |
| Headstock fasteners | Apart from buffer mounting bolts, the end beams were blank. | Add 28 small hemispherical fixings per beam: paired inner and outer vertical groups. | P2 gives a traceable grouped pattern; P1 independently shows double-column rows. Hidden counterparts, opposite-end repetition and exact count remain inferred. Ø0.32 mm/0.14 mm exposed relief are fine-resin representation choices. |
| Lower end V-bracket | Visible paired straps and a slotted tip were absent. | Add a neutral shape to each existing headstock: about 9 mm wide and 5 mm drop, transverse centre ±8 mm. | P1/P2 support appearance; purpose, handedness and original VBB carry-over remain inferred. It is not designated or designed as a step. |
| Screw coupling appearance | Only an empty pilot slot existed in the assembled appearance. | Add two native bought-coupling references, one at each end: open drawhook, oval links, screw boss and tommy bar. | D1 specifies BR screw couplings and both end photos show them. Local reference dimensions are approximate. They are not printable working couplings, do not claim fit, and are excluded from printable meshes/manufacturing STEP. |

The 25 printed vehicle components remain the same parts. Bought-metal references increase from two pipe references to four references including the two couplings. No FDM component geometry has changed in this sub-audit.

## Handbrake tracing and real variation

P1's side plane was rectified using the same door-plane quadrilateral as the earlier study: (129,378), (903,337), (902,562), (132,570) in the 1280 × 960 image. The horizontal calibration uses projected axle centres (275,643) and (769,644), separated by 6325/76.2 = 83.005249 mm. The axle and brake lever sit outside the door plane, so this is an approximate tracing calibration rather than a precision works drawing.

| P1 traced feature | Original image point, px | Local u, mm | Approximate Z above rail, mm |
|---|---:|---:|---:|
| Pivot | 607, 618 | 16.11 | 9.48 |
| Lever before upward crank | 818, 610 | 48.86 | 10.44 |
| Guide top | 838, 578 | 51.82 | 14.24 |
| Guide lower end | 839, 653 | 52.00 | 5.33 |
| Grip inner end | 849, 589 | 53.44 | 12.92 |
| Grip outer end | 881, 587 | 58.12 | 13.14 |

The vertical values use the 1994 mm doorway height and the axle-height datum; because the points are in different depth planes, ±1.5–2 mm model uncertainty is more honest than the two-decimal calculation display. R02 rounds these coordinates to stable engineering values. The controls specify local **u**, increasing rightwards when viewed from outside, rather than global X on both sides.

P2 and P3 show the guide **inboard** of the adjacent right-hand axle. P1 places it **outboard**. The difference survives independent visual review and cannot be dismissed as cropping. The P2 draft rectification gives guide u roughly +22 to +24 mm, but its strong obliquity, uncertain pivot and depth differences make this estimate much less reliable than P1. It is retained as variant evidence, not incorporated into R02's selected P1 layout. We cannot distinguish a side difference, vehicle difference or later alteration from these three photographs. We do not claim an asymmetric combination of two different vehicles as a confirmed same-vehicle arrangement.

## End-beam fixing trace

P2's end-face planar trace used approximate springing/floor corners (179,181), (511,83), (513,566), (179,547). Its horizontal scale depends on the existing 34.2 mm inferred body width; its vertical span uses a 43.5 mm approximate springing datum and the production floor height. This is sufficient to place visible fixing groups but does **not** independently verify the body width or a works drilling schedule.

Visible inner pairs near image x251/263 give |Y| about 8.0/6.5 mm and Z approximately 15.1, 13.8, 12.45 and 11.1 mm. The visible near-corner pair x486–502 gives |Y| approximately 15/16 mm with Z around 14.85, 13.9 and 13.05 mm. These approximate values become the restrained R02 pattern. A sensible placement uncertainty is around ±0.5 mm vertically and ±1 mm transversely. Hidden repetitions are inferred. The added relief clears the existing buffer plates, coupling slot and wire seats in the source definitions; the revised assembly still requires normal build verification.

## Inventory of retained details and unresolved fidelity

| Feature | What is supported | What remains inferred or unverified | Action |
|---|---|---|---|
| Wheelbase and main envelope | D1 principal dimensions; R01 native expressions already use metric/76.2. | Actual bought wheelset, axle and bearing fit. | Preserve; no repeat fit claim. |
| Solebar silhouette | D1 shows raised lower bays above the axles; photos show open channels. | 3.4 mm channel depth, 1.2 mm rise, 10.5 mm bay half-length and local flange/web gauges remain approximations. The eleven stiffener locations per side are not individually established by these dark photos. | Preserve the accepted outline; do not pretend an exact stiffener schedule was recovered. |
| Springs | P2 shows a long top plate and progressively shorter lower leaves, ends higher than the centre. | Exact leaf count cannot be securely counted. Ten model leaves, 18 mm span, 0.55 mm sag, 0.18 mm bands/0.1 mm gaps and centre-band section remain photo-informed/modelling choices. The experimental drawing cannot certify production leaf count. | Preserve, explicitly qualify. |
| W-irons and suspension links | Inclined outer legs, visible spring-end eyes and linked suspension are supported. D1 names FAT 4 U.I.C. | Exact hanger cheek pairs, open slots, pin spacing/angles, keeper section and casting details are not recovered. Current rigid plates and hidden mounting tabs are simplified. | Preserve; no claimed working suspension. |
| Axlebox | Rounded projecting front, central contrasting painted plug and squat body visible in P2. | Exact housing outline, dome section and physical plug diameter; painted area does not prove plug diameter. | Refine the dome only. |
| Buffer head | D1 fixes Ø457 mm; circular faces clearly visible. | Exact dish/convex curvature and whether there is a flat/convex pair on this subject are not established here. All four model heads retain shallow convex caps. | Preserve current explicit form assumption. |
| Buffer mount | Plate and bolt relief clearly present. | Four bolt positions, plate outline/corner radii, barrel step lengths and collar section are not a verified manufacturing pattern. Photographs obscure parts of both plates. | Retain four simple bolt heads; do not claim a confirmed count. |
| Air tread brakes | D1 explicitly says AIR BLOCK. Photos show underframe brake gear. | Exact shoe profiles, crossbeam sections, pull-rod route and all joints remain representative. R01's four shoes per axle and 0.6 mm radial wheel gap are modelling choices. | Preserve the accepted wheel clearance and block arrangement; no disc brakes. |
| Air reservoir/cylinder | Air-brake equipment is required by D1. | Current small cylinder/tank sizes, positions, brackets and rod details are low-visibility inferences. | Preserve labelled inferred parts. |
| Pipes and hoses | Original VBB requires through vacuum as well as air equipment; visible end hoses occur in later photos. | Straight underframe routes, handedness, bend radii and tail heights remain fitting templates, not traced original VBB pipework. | Preserve bought-wire reference/provision with explicit status. |
| Drawhook and screw coupling | Type from D1; prominent presence in P1/P2. | Actual product, hook section, link orientation, screw thread and physical fit. | Add modest bought-hardware references; keep pilot slot and require hardware measurement. |
| Lower end V-bracket | P1 shows paired diagonal straps and a short slotted/looped tip below the beam; P2 shows corresponding hanging members. | Function, exact placement, handedness and original VBB carry-over are not established. No primary source identifies it as a step. | Add the neutral photographed shape to the headstocks after root review, explicitly qualifying carry-over/handedness. No load-bearing step function. |
| Steps | No securely identified shunter step is recovered from these images. | The lower V-bracket must not be labelled a step from appearance alone. | Do not add an unsupported generic step. |
| Lamp irons / door stops | Small end/corner fittings are visible and fall within the body agent's concurrent review. | Exact hidden repeats and later alteration remain subject to that review. | Chassis audit does not alter body-owned fittings. |

## Implementation and checks

Changes are confined to `VBB_R02/source/vbb_chassis.py`. The revised module passed a Python syntax check. Separate startup probes reproduced the full imports, offscreen GUI initialisation, new document and all 89 merged parameter rows in approximately 0.5 seconds; the UCX/OpenGL warnings did not prevent document creation. No native CAD validation or slicing was rerun by this audit; root owns the focused integrated build checks. The new rounded heads/caps, lever profiles, pierced guides and coupling envelopes use ordinary native FreeCAD features and shared-parameter expressions, with no custom recompute proxy.

The main remaining consequential uncertainties are the opposite-side handbrake condition, exact original VBB end fittings/plumbing, spring/axlebox manufacturing detail, buffer bolt schedule and hidden air-brake rigging. Later VBA photographs cannot erase those evidence limits. Resin slicing, physical print, cure, hardware fit and running trials remain separate unperformed physical checks, not implied by this visual review.
