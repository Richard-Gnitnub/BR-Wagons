# ZCA Seahare 460165 project state

R01 represents 460165 in Loadhaul condition at Rugby on 21 April 2005. The stock record lists the wagon as ZAA to ZA008A in August 1994 and ZCA in January 1999. The latter entry leaves its design field blank. The photograph shows the former door bays, paired uprights and retained ribbed end. The Seahare conversion records specify strengthened sides, welded doors and a plain floor. [Prototype evidence](research/prototype-evidence.md)

The build pins the retained [Pike R02 master](../ZAA_PIKE/sources/R02/Native/BR_ZAA_Pike_R02.FCStd) to SHA-256 `057436034b85172f30dc504041c9aeb345c5ab697e5cd2e44efd2ee60f4a89e5`. Both wagons came from Shildon lot 3839. The standalone master preserves 53 exact donor definitions, including the underframe, ends, wheels and bearing references. The donor's native and manufacturing regression passed before the Seahare build. Baseline approval is pending. [Donor regression](sources/R01/Verification/donor-baseline-regression.json) · [Native build](sources/R01/Verification/native-build.json)

The two fixed sides retain the former door outlines. Each is a single printable solid with native seam webs, paired strengthening pieces, midbay ribs and coping. The seam depth is 0.60 mm, the cheek projection is 0.46 mm and the coping height control is 0.22 mm. These model dimensions, the opposite exterior and date-specific fittings remain provisional. The reviewed image obscures most of the cargo floor beneath aggregate. The [colour study](sources/R01/Views/loadhaul-colour-study.png) approximates the visible Loadhaul colours.

The master has SHA-256 `b5c5a61186afdc0f0c524a8aa241a135b63c1387ff518d4663d15aba663e632b`. A separate rebuild matched the geometry of all 55 classified definitions and the placements of all 103 links. [Independent native rebuild](sources/R01/Verification/native-reproducibility.json)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | Pinned FreeCAD recomputed 465 objects. Three parameter edits changed the fixed side geometry and restored cleanly. Isolated defects opened a seam, lowered the coping, fouled the deck or removed a fitted side. [Native verification](sources/R01/Verification/native-verification.json) |
| Inherited datums | PASS within check scope | 150.7874 mm over buffers, 82.9396 mm wheelbase and 16.8373 mm floor height. [Native verification](sources/R01/Verification/native-verification.json) |
| Fixed sides and floor | PASS within check scope | The sides seat on the deck with 0.07 mm nominal relief at each end. Eleven sampled print-assembly offsets cleared the deck and ends per side. The floor plugs are flush, and a 120 × 28 mm gauge cleared the cargo floor. [Native fit](sources/R01/Verification/body-fit.json) · [Placement samples](sources/R01/Verification/native-build.json) |
| Export geometry | PASS | One 44-solid STEP assembly, 43 watertight STLs and five geometry-only 3MF layouts passed. All 41 retained Pike STL files match their original bytes. The fixed-side checks detect missing reinforcement and a missing 3MF build instance. [Export verification](sources/R01/Verification/manufacturing-verification.json) · [Printed features](sources/R01/Verification/printed-features.json) · [Fresh export comparison](sources/R01/Verification/manufacturing-reproducibility.json) |
| Fresh slicing and physical trials | NOT RUN | Test side fit after curing, assembly and bearing fit, coupling movement, clearances and running with selected hardware. |
| Baseline and release | BLOCKED | Owner approval and physical evidence remain outstanding. |

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. Use fresh output paths to preserve the retained candidate.

```bash
source_dir=wagons/ZCA_SEAHARE/sources/R01
master="$source_dir/Native/BR_ZCA_Seahare_R01.FCStd"
donor_dir=wagons/ZAA_PIKE/sources/R02
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/check_body_fit.py" "$master" "$scratch/body-fit.json"
"$runtime" "$source_dir/Source/build_native.py" --donor "$donor_dir/Native/BR_ZAA_Pike_R02.FCStd" \
  --donor-census "$donor_dir/Verification/native_census.json" --output "$scratch/native"
"$runtime" "$source_dir/Source/compare_native_rebuild.py" "$master" \
  "$scratch/native/BR_ZCA_Seahare_R01.FCStd" "$scratch/native-reproducibility.json"
"$runtime" "$source_dir/Source/check_defects.py" "$master" "$scratch/native-defects.json"
"$runtime" "$source_dir/Source/build_seahare_manufacturing.py" --repo "$PWD" \
  --master "$master" --output "$scratch/exports"
python3 "$source_dir/Source/compare_exports.py" "$master" "$source_dir" \
  "$scratch/exports" "$donor_dir" "$scratch/manufacturing-reproducibility.json"
"$runtime" "$source_dir/Source/check_seahare_printed_features.py" --repo "$PWD" --master "$master" \
  --source "$scratch/exports" --report "$scratch/printed-features.json"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views" --thumbnail "$scratch/zca-seahare.webp"
.venv/bin/python -m br_wagons regression --model ZCA_SEAHARE --report reports/zca-seahare-r01/regression.json
```

Run regression on a clean checkout. The first hosted Seahare regression checks source integrity under the trusted base policy. The proposed native and manufacturing policy runs locally against the exact submitted commit.
