# ZAA Pike DC460315 project state

R02 is the first saved Pike native development candidate. Owner baseline approval remains pending. Scope covers repair of the archived native build, the individual model identity, closed-dropside assembly states, alternative loads, and digital verification. The portable master has no live dependency on SPA or a shared component revision.

The [R01 archive](../../integration/historical-candidates/ZAA_PIKE/R01/) has SHA-256 `421c14727b99f55cf3150e77e9d66e605572c6c5b00cc6ac7b0fb976c20dd35d`. All 118 inventoried archive members and 117 internal checksums verified. The embedded SPA donor matches the retained R01 master with SHA-256 `c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d`.

The archived build stopped at `BallastFormer`. Its expressions mixed unitless spreadsheet values with explicit length constants. R02 uses consistent model-mm expressions in the relief boxes, loft sections and sleeper placement. All nominal numeric inputs remain as archived. The three native loads match the original neutral geometry within 0.000000101 mm on bounds and 3.1 × 10⁻¹¹ mm³ on volume. The exact R02 master has SHA-256 `057436034b85172f30dc504041c9aeb345c5ab697e5cd2e44efd2ee60f4a89e5`. [Native build](sources/R02/Verification/native-build.json) · [Independent rebuild](sources/R02/Verification/native-reproducibility.json)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | Pinned FreeCAD 1.1.4 reopened and recomputed 87 definitions and 387 links across six configurations. Three load parameter edits restored cleanly. [Independent CAD verification](sources/R02/Verification/native-verification.json) |
| Prototype datums | PASS within check scope | 150.7874 mm over buffers, 82.9396 mm wheelbase, 35.3806 mm body width and 16.8373 mm floor height. [SP020A evidence](research/prototype-evidence.md) |
| Load insertion | PASS within check scope | Ballast, spoil and sleepers each cleared eight vertical positions from 0 to 20 mm. The test uses one load at a time with the doors closed. [Native fit screen](sources/R02/Verification/load-fit.json) |
| Dropside removal | FAIL in vertical screen | 22 of 42 sampled vertical positions obstructed. The assembled model retains closed doors. Hinge motion is outside this revision. [Native fit screen](sources/R02/Verification/load-fit.json) |
| Export geometry | PASS | Four STEP assemblies, 74 watertight STLs and seven geometry-only 3MF layouts with 74 matching build instances. [Independent manufacturing verification](sources/R02/Verification/manufacturing-verification.json) |
| Defect fixtures | PASS | Detected an obstructed tray relief, tray overlap with the deck, a missing load link, an infilled mesh bore, disconnected geometry and a missing 3MF build item. [CAD](sources/R02/Verification/native-verification.json) · [Manufacture](sources/R02/Verification/manufacturing-verification.json) |
| Running screen | Historical proxy | The retained R01 model pair first met its screening margin on sampled immediate reversals at 900 mm in the nominal Pike-to-Pike case. Actual coupling articulation, loads and trackwork still need testing. [R01 archive](../../integration/historical-candidates/ZAA_PIKE/R01/) |
| Fresh slicing and physical trials | NOT RUN | Verify intended machine profiles, load retention, bearing fit, coupler swing and loaded running. |
| Baseline and release | BLOCKED | Owner approval and physical evidence are pending. |

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. Use fresh output paths to preserve the retained candidate. FCStd saves and STEP exports can carry timestamps.

```bash
source_dir=wagons/ZAA_PIKE/sources/R02
master="$source_dir/Native/BR_ZAA_Pike_R02.FCStd"
archive=integration/historical-candidates/ZAA_PIKE/R01/BR_ZAA_Pike_R01_Engineering_Candidate.zip
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/build_native.py" --archive "$archive" --output "$scratch/native-build"
"$runtime" "$source_dir/Source/build_pike_manufacturing.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
"$runtime" "$source_dir/Source/check_load_fit.py" "$master" "$source_dir/Verification/native_census.json" "$scratch/load-fit.json"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views"
.venv/bin/python -m br_wagons regression --model ZAA_PIKE --report reports/pike-r02/regression.json
```

Run regression on a clean checkout. The first R02 pull request uses source integrity in GitHub Actions under the trusted base policy. Pike-specific semantic checks run locally against the proposed policy.
