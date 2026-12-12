# HFA 358764 project state

R01 is a standalone native development candidate for HFA 358764 at Margam Knuckle Yard on 23 September 1994. The dated photograph shows the HFA plate and the aerodynamic canopy. The individual record identifies the design as HF001A. The canopy is a removable model part. Its dimensions, mounts, exact markings and the date-specific donor equipment remain provisional. [Prototype evidence](research/prototype-evidence.md)

The build pins the retained [HAA R02 native donor](../HAA/sources/R02/Native/HAA_Hopper_R02.FCStd) to SHA-256 `245d95554903f66619e6b46f66be5c3f807ef97da26b2ed6d80115843a352b8a`. All 23 donor geometry definitions match, including 21 printable solids and two reference wheelsets. The portable HFA master has no live dependency on the HAA file. Owner baseline approval remains pending.

The R01 canopy rises 5.2 mm above the 42.8 mm donor rim. It tapers inward to a 22.6 mm outside breadth below the upper lip. The nominal loading opening at the upper profile is 20.5 mm wide. The 1.05 mm wall control is a plan offset. The locating tabs use 0.25 mm nominal relief per side. These values define the modelling candidate and require prototype or physical trial evidence for acceptance. The exact master has SHA-256 `2d9f31030d47525ef765f85c41d913ae71dfb6052262d1d4ec18963cb86173f0`. [Native build](sources/R01/Verification/native-build.json) · [Independent rebuild](sources/R01/Verification/native-reproducibility.json)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | FreeCAD 1.1.4 reopened and recomputed 25 definitions and 72 links across four states. Canopy rise, wall offset and upper breadth edits restored cleanly. [Independent CAD verification](sources/R01/Verification/native-verification.json) |
| Inherited donor datums | PASS within check scope | 73.0 mm wheelbase, 105.0 mm over headstocks and 118.667 mm over buffer faces. [Native verification](sources/R01/Verification/native-verification.json) |
| Aperture and fit | PASS within check scope | The seated canopy cleared the donor through seven sampled vertical lift positions. Three passage gauges cleared the canopy. Lowering the canopy 0.5 mm deliberately fouled the hopper rim. [Native fit check](sources/R01/Verification/canopy-fit.json) |
| Export geometry | PASS | Two assembly STEP files and 23 watertight resin STLs, including a separate canopy and end-fit coupon. The four geometry-only 3MF layouts contain 23 instances that match the inspected meshes. A deliberately blocked canopy STL failed the passage check. [Independent export verification](sources/R01/Verification/manufacturing-verification.json) · [Printed feature checks](sources/R01/Verification/printed-features.json) · [Fresh export comparison](sources/R01/Verification/manufacturing-reproducibility.json) |
| Fresh slicing and physical trials | NOT RUN | Verify canopy fit and retention after curing and finishing. Check bearing fit, coupling, brakes, clearances and running with the intended hardware. |
| Baseline and release | BLOCKED | Owner approval and physical trial evidence remain outstanding. |

The [fit coupon STL](sources/R01/Manufacture/Fit_Trials/Resin/Canopy_End_Fit_Coupon.stl) carries a section of the positive end and locating detail. Check the coupon against the intended hopper rim after curing and finishing. The 3MF layouts carry geometry for review. Machine-specific orientation, support and slicing remain separate.

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. Use fresh output paths to preserve the retained candidate. FreeCAD saves and STEP exports can carry timestamps.

```bash
source_dir=wagons/HFA/sources/R01
master="$source_dir/Native/BR_HFA_R01.FCStd"
donor_dir=wagons/HAA/sources/R02
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/build_native.py" \
  --donor "$donor_dir/Native/HAA_Hopper_R02.FCStd" \
  --donor-components "$donor_dir/Source/historical/components.json" \
  --output "$scratch/native-build"
"$runtime" "$source_dir/Source/build_hfa_manufacturing.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
python3 "$source_dir/Source/compare_exports.py" "$master" "$source_dir" "$scratch/exports" \
  "$donor_dir/Source/historical/components.json" "$scratch/manufacturing-reproducibility.json"
"$runtime" "$source_dir/Source/check_hfa_printed_features.py" --repo "$PWD" --master "$master" \
  --source "$scratch/exports" --report "$scratch/printed-features.json"
"$runtime" "$source_dir/Source/check_canopy_fit.py" "$master" "$scratch/canopy-fit.json"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views"
.venv/bin/python -m br_wagons regression --model HFA --report reports/hfa-r01/regression.json
```

Run regression on a clean checkout. Hosted checks use source integrity under the trusted base policy for the first HFA pull request. HFA-specific CAD and manufacturing checks run locally against the proposed policy.
