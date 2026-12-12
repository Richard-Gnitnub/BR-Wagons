# Hays TEA STL 85706 project state

R01 represents the TE004A tanker photographed at Warrington Walton Old Junction on 25 February 1989. The photographed flank reads STL 85706 and the end reads 8006. The model is a known-number representative for Maryport. The photographed Target 57 tanker remains unidentified. [Prototype evidence](research/prototype-evidence.md)

BR diagram TE004A establishes the basic vehicle dimensions. The table records OO values at 1:76.2. Bogie detail, tank and fitting sections and practical model interfaces remain provisional. No owner-approved engineering baseline exists for this candidate.

| Drawing datum | OO dimension |
| --- | ---: |
| Length over buffers | 195.932 mm |
| Length over headstocks | 179.659 mm |
| Tank envelope | 164.042 mm |
| Bogie centres | 130.000 mm |
| Each bogie wheelbase | 26.247 mm |
| Total width | 30.840 mm |
| Height above rail | 50.787 mm |

The tank has two hollow shell sections, separate dished heads and a keyed sleeve. The frame separates at its centre and locates on a joiner. Four wheelset reference solids show the envelopes for bought OO wheelsets. The colour study approximates the visible Hays finish. [Exploded view](sources/R01/Views/exploded.png) · [Colour study](sources/R01/Views/hays-colour-study.png)

The retained FreeCAD master has SHA-256 `1518a8e33f69509fb829b2b53d84adf0a785078e110be148222ffcb0d7a6bd77`. An independent build matched the geometry of all 28 definitions and the placements and geometry of all 54 links. [Native rebuild comparison](sources/R01/Verification/native-reproducibility.json)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | FreeCAD 1.1.4 recomputed 310 objects. The regression detected an obstructed barrel passage, a narrowed joiner pocket and an omitted fitted sleeve. [Native verification](sources/R01/Verification/native-verification.json) |
| Fitted clearance | PASS within check scope | All 276 pairs of fitted solids cleared at the nominal pose. Seated gaps were at least 0.13 mm at the keyed sleeve, 0.10 mm at each head and 0.14 mm at the frame joiner. [Fitted clearance](sources/R01/Verification/fitted-clearance.json) · [Native fit](sources/R01/Verification/native-fit.json) |
| Bogie movement | PASS within check scope | Both bogies and their wheelset envelopes cleared the tested geometry at 1° increments from −15° to +15°. Wheelset and pin dimensions, curve radius and couplings require a running trial. [Native fit](sources/R01/Verification/native-fit.json) |
| Export geometry | PASS | One 24-solid STEP assembly, 22 watertight STLs (18 resin and four FDM), and six geometry-only 3MF layouts passed. Fresh exports matched all 29 retained files after normalising the STEP header timestamp. [Manufacturing verification](sources/R01/Verification/manufacturing-verification.json) · [Fresh export comparison](sources/R01/Verification/manufacturing-reproducibility.json) |
| Printable features | PASS within check scope | Mesh probes check cavities and seats in the STL and the corresponding 3MF placements. Disposable fixtures detected an obstructed tank shell and a missing 3MF build instance. [Printed feature checks](sources/R01/Verification/printed-features.json) |
| Fresh slicing and physical trials | NOT RUN | Check supports and drainage during slicing. Trial the tank and frame joints after curing, fit the selected wheelsets and couplings, then run the assembled wagon through the intended trackwork. |
| Baseline and release | BLOCKED | Owner approval and physical trial evidence remain outstanding. |

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. The commands direct generated files to a fresh directory.

```bash
source_dir=wagons/TEA_HAYS/sources/R01
master="$source_dir/Native/BR_TEA_Hays_85706_R01.FCStd"
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/build_native.py" --design "$source_dir/Source/hays_design.json" --output "$scratch/native"
"$runtime" "$source_dir/Source/compare_native_rebuild.py" "$master" \
  "$scratch/native/BR_TEA_Hays_85706_R01.FCStd" "$scratch/native-reproducibility.json"
"$runtime" "$source_dir/Source/check_fitted_clearance.py" "$master" "$scratch/fitted-clearance.json"
"$runtime" "$source_dir/Source/verify_native_fit.py" "$master" "$scratch/native-fit.json"
"$runtime" "$source_dir/Source/build_hays_manufacturing.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
python3 "$source_dir/Source/compare_exports.py" "$master" "$source_dir" \
  "$scratch/exports" "$scratch/manufacturing-reproducibility.json"
"$runtime" "$source_dir/Source/check_hays_printed_features.py" --repo "$PWD" --master "$master" \
  --source "$scratch/exports" --report "$scratch/printed-features.json"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views" --thumbnail "$scratch/tea-hays.webp"
.venv/bin/python -m br_wagons regression --model TEA_HAYS --report reports/hays-r01/regression.json
```

Run regression on a clean checkout. The hosted regression checks source integrity under the trusted base policy. Run the proposed native and manufacturing policy locally against the exact submitted commit.
