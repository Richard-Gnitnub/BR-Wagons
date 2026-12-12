# FPA 400193 project state

R02 is the first saved native development candidate for FPA 400193. No baseline has owner approval. R02 carries forward the R01 nominal geometry. The work covers the native master, component presentation, manufacturing geometry, verification and running-clearance screening. No shared component revision is pinned.

The [archived R01 delivery](../../integration/historical-candidates/FPA/R01/) remains preserved with SHA-256 `125a9a9e91fd14fb752ae6d335d0424d45fbf7d6319582ce28c223584ef249e3`. Its 59 checksummed archive members verified and its FreeCAD macro executed successfully. The R02 geometry spec matches the R01 spec byte for byte. The R02 native master has SHA-256 `7796da773957d727ddfb4f989d0e353c3a5a73f5d028712d36e70107322d3554`. [Source manifest](baselines/R02/manifest.json), [build reproducibility](sources/R02/Verification/reproducibility.json)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | FreeCAD 1.1.4, OCCT 7.8.1 and Python 3.13.16. Reopen and recompute, 12 component definitions, 45 links in four configurations, three parameter edits and restoration. [Independent native check](sources/R02/Verification/native-verification.json) |
| Assembly geometry | PASS | 147.651 mm over buffers and 83.005 mm wheelbase. Cavity, ballast pocket and bearing seats sampled. Container seating and removable carrier checked against the nominal geometry. [Native policy](../../engineering/standards/models/FPA.json) |
| Export geometry | PASS | STEP round-trip for three assemblies. Ten closed, bed-oriented STLs and two 3MF layouts with ten matching build instances. Wheelsets remain reference geometry. [Independent export check](sources/R02/Verification/manufacturing-verification.json) |
| Defect fixtures | PASS | Disposable link rotation, carrier interference and a missing 3MF build item were detected. [Fixture report](sources/R02/Verification/negative-evidence.json) |
| Fresh slicing and physical trials | NOT RUN | Select actual wheelsets, bearings and couplers. Slice on intended FDM and resin setups, print, measure the fits and run the assembled wagon. |
| Baseline and release | BLOCKED | Owner approval and physical evidence are pending. |

## Running-clearance screen

The screen positions a pair of identical rigid FPA models by their wheelbase chords. It uses frame and buffer bounding rectangles from the exact R02 master. The reversal has a direct tangent join. Gap values are straight-track buffer-face spacing. The screen uses 121 samples per reversal and 0.25 mm gap increments.

| Radius | Both routes clear at the inherited 3.00 mm gap | First tested gap clear on both routes |
| ---: | --- | ---: |
| 505 mm | No | 3.75 mm |
| 572 mm | No | 3.25 mm |
| 600 mm | No | 3.25 mm |
| 900 mm | Yes | 3.00 mm |
| 1,200 mm | Yes | 3.00 mm |

These gaps are sampled overlap results. Running acceptance requires tests with the chosen couplers and wheelsets, tolerances, mixed vehicles and relevant trackwork. [Exact-master clearance report](sources/R02/Verification/running-clearance.json)

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. Build and exports use disposable output paths. FCStd saves and STEP exports can carry timestamps. The build reproducibility record compares the measured geometry and native checks.

```bash
source_dir=wagons/FPA/sources/R02
master="$source_dir/Native/BR_FPA_R02.FCStd"
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/build_native.py" "$scratch/native-build"
"$runtime" "$source_dir/Source/build_fpa_manufacturing.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views"
"$runtime" "$source_dir/Source/screen_clearance.py" "$master" "$scratch/running-clearance.json"
"$runtime" wagons/FPA/tests/fpa_negative_evidence.py --repo "$PWD" --source "$source_dir" \
  --policy engineering/standards/models/FPA.json --output "$scratch/negative-evidence.json"
.venv/bin/python -m br_wagons regression --model FPA --report reports/fpa-r02/regression.json
```

Run regression on a clean checkout. The hosted pull request check loads protection policy from the trusted base. The first R02 pull request therefore uses source integrity in the hosted check, while the listed FPA semantic checks run locally against the proposed FPA policy.
