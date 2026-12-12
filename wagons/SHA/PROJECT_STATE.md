# SHA 460726 project state

R02 is the first saved SHA native development candidate. Owner baseline approval remains pending. Scope covers execution and repair of the R01 native recipe, independent model identity, presentation, print geometry and digital verification. The R01 design inputs remain the nominal basis.

The [R01 archive](../../integration/historical-candidates/SHA/R01/) has SHA-256 `f8aa958f045a06d51da629b89a584beabbcc21ae054e627588f9d31c8ef37477`. All 118 inventoried archive members and 117 internal checksums verified. The embedded SPA R01 donor matches the retained SPA master with SHA-256 `c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d`. The portable SHA master has no live dependency on SPA or a shared component revision.

The archived build stopped at the first locator ring because its bore expression combined a unitless sheet value and a clearance specified as a length. R02 uses the same 7.5 mm nominal pin and 0.25, 0.50 and 0.75 mm diametral clearance steps on a consistent model-mm basis. The nominal coil-eye clearance is 0.25 mm radially. The exact R02 master has SHA-256 `29a6dd1b2258149831147e3f73c86727a1e1794988e1bc78527a48a507f98bea`. [Native build evidence](sources/R02/Verification/native-build.json), [independent rebuild](sources/R02/Verification/native-reproducibility.json)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | Pinned FreeCAD 1.1.4. Reopened and recomputed 94 definitions, with 253 links in four configurations. Checked three parameter edits and restored the geometry. [Independent CAD verification](sources/R02/Verification/native-verification.json) |
| Prototype datums | PASS within check scope | 150.7874 mm over buffers, 82.9396 mm wheelbase, 35.3806 mm overall body width and 16.8373 mm floor height. [SH003A evidence](research/prototype-evidence.md) |
| Coils and locators | PASS within check scope | Three coils lifted individually in nine sampled positions from 0 to 15 mm, with the other coils seated. Zero volumetric overlap in the screen. [Coil lift report](sources/R02/Verification/coil-lift.json) |
| Export geometry | PASS | Empty and loaded STEP round trips, 78 watertight STL meshes and 78 matching build instances across five geometry-only 3MF layouts. [Independent manufacturing verification](sources/R02/Verification/manufacturing-verification.json) |
| Defect fixtures | PASS | Obstructed coupon bore, coil/locator overlap, missing assembly link, and STL and 3MF defects detected in disposable inputs. [CAD](sources/R02/Verification/native-verification.json) · [Manufacture](sources/R02/Verification/manufacturing-verification.json) |
| Interior and livery | BLOCKED | Locate the interior arrangement or a dated view for locker, spigots and load details. Resolve sides and markings with suitable photographs. |
| Fresh slicing and physical trials | NOT RUN | Check intended machine profiles, material, bearing fit, coupling articulation, load retention and loaded running. |
| Baseline and release | BLOCKED | Owner approval and physical evidence are pending. |

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. Use fresh output paths to preserve the retained candidate. FCStd saves and STEP exports may carry timestamps.

```bash
source_dir=wagons/SHA/sources/R02
master="$source_dir/Native/BR_SHA_R02.FCStd"
archive=integration/historical-candidates/SHA/R01/BR_SHA_R01_Engineering_Candidate.zip
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/build_native.py" --archive "$archive" --output "$scratch/native-build"
"$runtime" "$source_dir/Source/build_sha_manufacturing.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
"$runtime" "$source_dir/Source/check_coil_lift.py" "$master" "$source_dir/Verification/native_census.json" "$scratch/coil-lift.json"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views"
.venv/bin/python -m br_wagons regression --model SHA --report reports/sha-r02/regression.json
```

Run regression on a clean checkout. The hosted pull request check uses the trusted base policy. The first R02 pull request verifies SHA source integrity in GitHub Actions, with the new SHA semantic checks run locally.
