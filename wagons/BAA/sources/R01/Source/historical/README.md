# BR BAA R01

OO gauge, 1:76.2. BAA-M 900276 to BA002A, with optional removable coils. BR Ashford built the wagon under lot 3860 in 1976. Jamerail records it loaded at Llanwern Steelworks exchange sidings on 2 November 1988. The finish interprets the dark weathered colours in the dated photograph. Its underlying paint specification remains open.

## Open the model

Open `native/BR_BAA_R01.FCStd` in FreeCAD 1.1.4 or a compatible build. Expand **03 Assembled wagon**. Toggle that group off before enabling **04 Exploded wagon** or **05 Exploded FBT6 bogie**. Every displayed component links to the same saved native definition. Enable **08 Optional three-coil load** alongside the assembled wagon for the photographed load silhouette.

Open **01 Dimensions, fit and articulation** in FreeCAD's Spreadsheet workbench. Yellow inputs are the intended edits. Blue values are formulas. The assembly origin sits at the midpoint between headstocks on the railhead plane. +X points to end B. +Y corresponds to the left side in the placement artwork. The source uses millimetres. `records/dimensions_parameters.csv` gives the scope and sources of each main input.

## Build, check and manufacture

Read the illustrated engineering guide in `docs/` before printing. The STEP assembly represents the assembled CAD geometry. Component STLs and geometry-only 3MFs contain printable parts and trial coupons. Steel mesh, wheelsets, wire, brass bearings and fasteners are fabricated or bought. STEP envelopes for these items are supplied for fit studies. Use the manifest quantities when selecting or duplicating parts. Run test coupons before selecting a build allowance. Physical fit and running remain NOT RUN.

`docs/Prototype_Evidence.md` records the historical basis and gaps. `records/component_provenance.csv` documents the classification of every part. `records/native_verification.json`, `records/export_verification.json`, the geometric running records, and the guide give digital results and limits. See `docs/Reproduce.md` for actual build commands and `SHA256SUMS.txt` for delivery integrity.
