# Hays TEA STL 85706 project state

R02 represents the TE004A tanker photographed at Warrington Walton Old Junction on 25 February 1989. The photographed flank reads STL 85706 and the end reads 8006. The model is a known-number representative for Maryport. The photographed Target 57 tanker remains unidentified. [Prototype evidence](research/prototype-evidence.md)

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

R02 replaces the domed heads with an inferred tangent knuckle and broader crown. It adds a raked ladder, guarded end platform, open treads, a separate lower valve deck and a flank pipe. The flanged underframe has slimmer saddle webs and open bogie sideframes with coil and journal detail. The buffer faces have rounded corners. The tank and frame retain keyed assembly joints. [R01 assembly](sources/R01/Views/assembled.png) · [R02 assembly](sources/R02/Views/assembled.png) · [R02 exploded view](sources/R02/Views/exploded.png)

The colour study uses the Warrington flank and end. The lettering and hazard panel are approximate render markings. The separate flank pipe uses a fine model section to fit within the drawing width. Thin railings, treads and pipework need support, cure and handling trials. [R02 colour study](sources/R02/Views/hays-colour-study.png) · [R01 source manifest](baselines/R01/manifest.json)

**Fine-scale work required.** Richard has deferred further detailing until he returns to this wagon. R02 remains the current development candidate.

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | The rebuilt master and its independent replay match all 29 definitions and 56 links. The checked datums include the original buffer, wheel and tank dimensions. [Native verification](sources/R02/Verification/native-verification.json) · [Native rebuild comparison](sources/R02/Verification/native-reproducibility.json) |
| Fitted clearance | PASS within check scope | All 300 fitted part pairs cleared at nominal pose. The fitted width across the pipe and opposite tank band is 30.794 mm against a 30.840 mm drawing limit. [Fitted clearance](sources/R02/Verification/fitted-clearance.json) · [Native fit](sources/R02/Verification/native-fit.json) |
| Bogie movement | PASS within check scope | Both bogies and their wheelset envelopes cleared the sampled poses at 1° increments from −15° to +15°. Track radius and coupler movement require a running trial. [Native fit](sources/R02/Verification/native-fit.json) |
| Export geometry | PASS | One 25-solid STEP assembly, 23 watertight STLs and six geometry-only 3MF layouts passed. Fresh exports matched all 30 files after normalising the STEP header timestamp. [Manufacturing verification](sources/R02/Verification/manufacturing-verification.json) · [Fresh export comparison](sources/R02/Verification/manufacturing-reproducibility.json) |
| Printable features | PASS within check scope | Added probes for the open bogie frames, coil relief, rounded buffer faces, grating, ladder and valve fittings on actual STL and 3MF geometry. [Printed feature checks](sources/R02/Verification/printed-features.json) |
| Fresh slicing and physical trials | NOT RUN | Check supports and drainage during slicing. Trial the tank and frame joints after curing, fit the selected wheelsets and couplings, then run the assembled wagon through the intended trackwork. |
| Baseline and release | BLOCKED | Owner approval and physical trial evidence remain outstanding. |

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. The commands direct generated files to a fresh directory.

```bash
source_dir=wagons/TEA_HAYS/sources/R02
master="$source_dir/Native/BR_TEA_Hays_85706_R02.FCStd"
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/build_native.py" --design "$source_dir/Source/hays_design.json" --output "$scratch/native"
"$runtime" "$source_dir/../R01/Source/compare_native_rebuild.py" "$master" \
  "$scratch/native/BR_TEA_Hays_85706_R02.FCStd" "$scratch/native-reproducibility.json"
"$runtime" "$source_dir/../R01/Source/check_fitted_clearance.py" "$master" "$scratch/fitted-clearance.json"
"$runtime" "$source_dir/../R01/Source/verify_native_fit.py" "$master" "$scratch/native-fit.json"
"$runtime" "$source_dir/Source/build_hays_manufacturing.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
python3 "$source_dir/Source/compare_exports.py" "$master" "$source_dir" \
  "$scratch/exports" "$scratch/manufacturing-reproducibility.json"
"$runtime" "$source_dir/Source/check_hays_printed_features.py" --repo "$PWD" --master "$master" \
  --source "$scratch/exports" --report "$scratch/printed-features.json"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views" --thumbnail "$scratch/tea-hays.webp"
.venv/bin/python -m br_wagons regression --model TEA_HAYS --report reports/hays-r02/regression.json
```

Run regression on a clean checkout. The hosted regression checks source integrity under the trusted base policy. Run the proposed native and manufacturing policy locally against the exact submitted commit.
