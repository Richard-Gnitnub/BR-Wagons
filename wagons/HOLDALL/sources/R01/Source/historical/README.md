# Norsk Hydro Holdall R01

**OO, 1:76.2 · closed running configuration · editable native FreeCAD model**

The intended wagon is **83 80 4741 012-4P at Tyne Yard on 12 April 1988**, identified in Paul Bartlett’s catalogue as a Norsk Hydro–Isis Holdall, diagram ILE690, built by Waggon Union in 1987. [Source: Paul Bartlett catalogue](https://paulbartlett.zenfolio.com/ferrynorskhydro). This is a separate R01 project; the accepted donor projects remain preserved.

**Historical acceptance remains NOT RUN.** The selected photograph’s pixels and the original ILE690 diagram were not obtained. The model uses inspected production-family photographs, later operator dimensions and explicitly recorded engineering interpretations. Exact works identity, production batch, ownership / leasing chain, 1988 TOPS classification, continental suffix, ratings and some equipment remain unresolved. Keep **Holdall / E690 family** as the provisional description. Neither later IWA nor an unverified IPA / Sfins suffix has been applied as a model marking.

Printing, washing, curing, physical assembly fit, paint / transfer application and track running are **NOT RUN**. Digital checks apply only to the recorded method and scope; inspect any FAIL result before manufacture. The supplied 3MF files contain separated geometry and proposed geometric layouts, not supported or sliced printer jobs.

## Start here

| File or directory | Use |
|---|---|
| `Norsk_Hydro_Holdall_R01.FCStd` | Editable native master. Ordinary changes use the saved native features and normal FreeCAD recompute. |
| `reports/Norsk_Hydro_Holdall_R01_Engineering_Guide.pdf` | Evidence, geometry, donor methods, manufacturing, component register, illustrated assembly and remaining work. |
| `reports/Norsk_Hydro_Holdall_R01_Engineering_Guide.html` | Editable self-contained HTML with the same guide content and embedded model views. |
| `reports/Norsk_Hydro_Holdall_R01_Verification_Report.pdf` | Measured native, export, regeneration, display and curve checks, with historical and physical gates kept separate. |
| `reports/Norsk_Hydro_Holdall_R01_Verification_Report.html` | Editable companion to the verification PDF. |
| `records/prototype_record.json` | Registration, classification, builder, ownership, branding, source roles and historical uncertainties. |
| `records/feature_inventory.csv` | Both sides, both ends, hood / roof, underframe and bogies; observed, inferred and unresolved features. |
| `records/parameter_inventory.csv` | Driving, derived and presentation parameters, units / formulas, evidence categories and intended effects. |
| `records/component_provenance.csv` and `records/donor_audit.json` | Every component’s decision and the actual preserved donor-file audit. |
| `records/manufacturing_brief.md` and `records/manufacturing_plan.json` | Processes, explicit fit meanings, materials, hardware and assembly order. |
| `records/*verification.json` | Complete machine-readable measured results; these remain the authoritative detailed records. |
| `exports/` | Assembly / individual STEP, separated resin and FDM STL, individual 3MF and geometry-only layouts. |
| `views/` | Assembled, exploded, orthographic and detail images rendered from the actual exported geometry. |
| `artwork/` | Traced comparative branding, caption-based registration, millimetre placement records and their limitations. |
| `source/` | Complete native authoring, export, verification, rendering and report source. |
| `SHA256SUMS.txt` | Final packaged file checksums. Run `sha256sum -c SHA256SUMS.txt` from the project directory. |

The guide explains every consequential inference. In particular, branding derives from the photographed side of 010-8P in 1990; opposite-side markings and weathering have not been mirrored. Prototype 000-0 under ILE552 / ILE576 was excluded from production construction. More accessible unbranded or Cargowaggon examples were retained as comparators, not substituted as the requested dated identity.

## Native editing

Open the FCStd in FreeCAD, then open **Parameters**. Change the appropriate driving value and use **Recompute**. No external builder, custom Python proxy, donor model or network service is required for ordinary edits. Keep model dimensions in millimetres.

- **Datums:** X runs along the wagon, Y across it, and Z = 0 is railhead. X = 0 is the vehicle midpoint. End A is negative X, end B positive X; side L is negative Y.
- **Driving controls:** principal envelope, hood profile stations, wall and rib sections, bogie centres / wheelbase, wheel and bearing candidates, pivot retention, joints, coupling provision and selected detail positions.
- **Derived controls:** formulas such as frame length and shoulder depth follow their parent dimensions. Informational ModelNotes describe evidence and do not drive geometry.
- **Presentation:** `Explode` multiplies the linked explosion offsets. Assembled and exploded links use the same component definitions. Export the authoritative definitions, not the exploded display links.
- **Articulation:** bogie / drawbar state and sampled clearance work remain distinct from an exploded presentation. Physical running capability needs real hardware and track tests.

Use the tested ranges and actual parameter-change results in `records/native_verification.json`. A successful bounded edit does not establish that arbitrary changes to topology or extreme dimensions will work. After a geometry or fit change, recompute, inspect the affected interfaces, rerun the relevant verification and regenerate the exports. Recalculate artwork stations after changing the body or hood bays.

## Manufacturing arrangement

Visible parts target **Formlabs Form Studio 1**, nominal envelope **200 × 125 × 235 mm** ([Formlabs envelope reference](https://formlabs.com/support/What-is-the-largest-part-I-can-print-on-a-Formlabs-printer/)). Alpha Model Resin V1 at **50 µm** is a proposed trial from recovered project records; installed material, exposure, shrinkage, support layout and curing behaviour remain unconfirmed. Long hoods remain separate, open underneath for access, and use concealed fastening / alignment provisions.

Concealed structural and functional parts target **Bambu Lab X1C**, nominal envelope **256 × 256 × 256 mm** ([manufacturer specification](https://public-cdn.bambulab.com/store/X1-Carbon%20tech%20specs.pdf); retrieval scope in the source record), with unfilled PLA, a **0.4 mm nozzle and 0.12 mm layers proposed**. These are job-specific structural choices. The Fine-Detail Railway Models profile’s 0.2 mm / 0.08 mm FDM starting point remains available where a coupon demonstrates a benefit.

Use bought metal wheelsets and brass pinpoint bearings. [Alan Gibson 4009 wheelsets and 4M63 bearings](https://www.alangibsonworkshop.com/catalogue.pdf) are purchase candidates, not physically qualified fits. Cup dimensions, flange / tyre profiles, screw lengths, washers and coupling clips require measurement. The NEM sleeve is a model interface; a selected coupling’s clip retention, pulling height, swing and reverse-curve behaviour remain untested.

The socket mouth sits 7.5 mm behind the buffer face. Assuming a coupling shoulder seats there, two nominal 8.63 mm Kadee No. 18 heads leave only **2.26 mm** straight buffer gap, so the passing 6 / 8 mm virtual-link cases do not qualify that hardware arrangement. No. 18 remains a dimensional comparison, not a 600 mm running recommendation. [Current No. 20 data](https://kadee.com/20-ho-scale-nem-362-european-style-couplers-extra-long-12-30mm-484-inch-3164) give 12.30 mm, implying 9.60 mm under the same seating assumption; the [older 2004 supplier instructions](https://www.kadee.com/media/documents/nem.pdf) instead give 11.68 mm. Measure the supplied part to resolve the conflict and assess the actual seating and chosen arrangement. No coupling SKU has a tested physical fit.

The fit table states **per-side, radial, diametral or total** for each allowance. Test the bearing ladder, actual centre splice, hood interface, thin panel, operating wheel and pivot-retention samples before committing the long parts. Print an extra actual `16_Handbrake_L` as the 0.30 mm rim / spoke trial alongside the 0.40 mm operating-wheel coupon. Final carrier print rotations point the cup bores upwards, like the bearing ladder; check actual blind depth, flange retention and horizontal screw / nut interfaces with a real carrier. Other FDM placements require slicer support / layer review; an unsupported chassis print is not claimed. Trial one actual bogie sideframe for its 0.22 mm leaves / 0.03 mm nominal gaps. Physical process success does not follow from a valid solid or watertight mesh.

## Regenerate in a separate working copy

Preserve the accepted delivery. Copy the entire project directory to a new working directory before running the build; `build_holdall.py` writes a new native master and manifest in its output project.

The recorded native runtime is in `records/build_manifest.json` and the verification files. The supplied Linux scripts use FreeCAD’s Python modules at `/usr/lib/freecad-python3/lib`; adapt that installation path if your local FreeCAD package uses another location. The native CAD operations require FreeCAD, Part, Mesh and MeshPart. Display metadata additionally uses FreeCADGui through an offscreen Qt session.

Rendering uses Python 3 with NumPy, Pillow, PyMuPDF, WeasyPrint and a C++17 compiler (`g++`). Reports use Python 3 and WeasyPrint. Nimbus Sans / Bold are the tested report fonts, with normal sans-serif fallbacks. These rendering and report packages are build-time tools; they are not saved-model recompute dependencies.

From the **working-copy project directory**, the full sequence is:

```bash
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_holdall.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_native.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py Norsk_Hydro_Holdall_R01.FCStd --evidence records/view_configuration.json
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/scan_interference.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_holdall.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/curve_assessment.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_exports.py
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_regeneration.py
python3 source/render_holdall.py
python3 source/make_reports.py
```

Run sequentially. The native verification deliberately makes representative edits, measures them, restores the baseline, saves, closes and reopens. Inspect its result before continuing. `configure_view.py` saves the final appearance metadata; placing it before export and readback keeps those records tied to the final native file. `scan_interference.py` checks positive-volume native intersections, including bought references; zero-volume contact alone does not prove a practical fit.

`verify_regeneration.py` copies the delivered source into an empty temporary directory, performs a fresh build, and compares the resulting native components against the accepted master without saving changes to that master. FCStd ZIP byte identity is not the criterion for regenerated geometry: timestamps and display metadata can differ. Component bounds, validity, connectivity, volume and, where necessary, two-way BRep differences provide the recorded comparison.

A separate native-only build can instead be directed to an empty directory:

```bash
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_holdall.py --output-dir /absolute/path/to/empty_build
```

`export_holdall.py`, `curve_assessment.py`, `verify_exports.py` and `render_holdall.py` accept `--root /absolute/path/to/project`. The native verification, interference scan and report scripts locate their project from their own source path, so keep a complete working copy when using the full sequence.

The optional mixed-stock curve comparison reads the separately preserved VBA R01 native file from a sibling `references/extracted/BR_VBA_200586_R01_Complete_Pack/VBA_R01/VBA_R01.FCStd`. Without that donor file the mixed-stock comparison remains **NOT RUN**; the Holdall build, its own curve checks and clean native regeneration do not depend on donor geometry. Do not replace that absence with guessed donor dimensions.

After regeneration, render and inspect the final PDFs and model views. Review exporter warnings, actual readback results, any FAIL curve cases and the report-generation input hashes. Once the working-copy outputs and review are final, run:

```bash
python3 source/package_project.py
```

This writes the complete project ZIP, its external SHA-256 file and package verification record in the parent directory; it also writes `SHA256SUMS.txt` inside the project. The packager reads back the actual ZIP and checks its CRC and every listed file digest. Temporary report-review images and FreeCAD backup copies are excluded. Use `--output-dir /absolute/path/to/delivery` to select another destination. Preserve the supplied delivery checksums as the record of the accepted package.

## Verification boundaries

The profile requests **0.01% View Deviation / 5° Angular Deflection** for saved display and **0.01 mm absolute / 5°** for standard mesh export. The profile’s selective finer starting point is **0.005 mm / 2°**. The actual buffer exports use a documented **0.005 mm / 5° exception** because the 2° attempt produced crossing facets. Both Side L guide assemblies use **0.005 mm / 4°** after the default B mesh exceeded the unchanged 0.5% volume-difference limit. Bought End B handrail references retain **0.01 mm / 5°** after replacing sharp cylinder elbows with native 0.60 mm centreline-radius quarter-torus bends, retaining 0.45 mm wire and the same sockets / endpoints. This is a provisional formed-wire choice; physical bending is untested. The warning / resolution records distinguish these native and tessellation corrections from the final readback. Relative deflection remains disabled. A meshing target is not a measured global surface-error bound or printer accuracy claim. Native curves, display tessellation and exported mesh quality are inspected separately.

The curve study includes **600, 900 and 1,200 mm** radii, both directions, declared rigid coupling assumptions and reverse curves. Read the sampled angle spacing, buffer gaps, exact interference results and any qualifications. The planar sweep assumes centred pivots and nominal fits: 0.20 mm diametral pivot allowance permits up to 0.10 mm radial displacement, which is not deducted from the reported gaps. Print / assembly variation, 0.15 mm axial play, cant and track twist remain outside that sweep. Static appearance, a pivot angle and a sampled BRep assessment do not establish physical track-running success.

The remaining historical priorities are the original ILE690 diagram / revisions, usable candidate photography, contemporary classification / registration records, manufacturer identity and dated equipment details. The remaining physical priorities are bought-hardware measurement, process coupons, long-panel stability, retention and service access, coupling selection, transfers and controlled track trials.
