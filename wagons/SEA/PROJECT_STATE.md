# SEA 461005 project state

R02 is the first saved SEA native development candidate. Scope covers recovery of the original archive, repair of the native build, the dated SE002A subject, two lift-off hood configurations and export verification. Owner baseline approval remains pending. The portable master has no live dependency on SPA or a shared component revision.

The [original R01 archive](../../integration/historical-candidates/SEA/R01/) was recovered from its source conversation. SHA-256 is `f189c229bc82be82a7e7a817e46eb669e6055578dc9c9bc0ae9b264466848c07`. All 203 members and 202 internal checksums verified. The embedded SPA donor matches the retained R01 master with SHA-256 `c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d`.

The archived recipe stopped at `HoodClosed`. R02 normalises the sheet values and runner cutter offsets to consistent model-mm arithmetic. Both hoods retain 17 editable profiles and eight native loft segments per hood. The runners retain spreadsheet-controlled cuts and the saddles retain native boxes. The remaining inferred components retain their original solid BREP geometry. The new definitions match original neutral BREP readback within 4.3 × 10⁻¹³ mm on bounds and 1.5 × 10⁻¹¹ mm³ on volume using the same FreeCAD kernel. The exact R02 master has SHA-256 `4840d12812bf68e44cd5cd7e70ce4a188fb3fcd9827db20f34dca3c5528b9df8`. [Native build](sources/R02/Verification/native-build.json) · [Independent rebuild](sources/R02/Verification/native-reproducibility.json)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | FreeCAD 1.1.4 reopened and recomputed 126 definitions and 401 links across five configurations. Three parameter edits restored cleanly. [Independent CAD verification](sources/R02/Verification/native-verification.json) |
| Dated subject and inherited datums | PASS within check scope | 461005, SE002A, extended hood at Cardiff Tidal. The inherited model measures 150.7874 mm over buffers and 82.9396 mm wheelbase. Hood profile dimensions and exact branding remain provisional. [Prototype evidence](research/prototype-evidence.md) |
| Static assembly and lift | PASS within check scope | Both fitted states passed overlap checks. Both complete hoods cleared eight vertical positions from 0 to 20 mm. Each of the six coils cleared five positions with the hood off and the other coils seated. [Native fit screen](sources/R02/Verification/hood-fit.json) |
| Export geometry | PASS | Two 96-solid STEP assemblies, 114 watertight STLs and eight geometry-only 3MF layouts containing 114 matching build instances. [Independent manufacturing verification](sources/R02/Verification/manufacturing-verification.json) |
| Defect fixtures | PASS | Detected obstructed runner channels, a lowered hood fouling the runners, an omitted hood link and STL and 3MF defects. [CAD](sources/R02/Verification/native-verification.json) · [Manufacture](sources/R02/Verification/manufacturing-verification.json) |
| Running screen | Historical proxy | R01 used SPA running datums with assumed SEA body width. Its nominal pairings first met the screening margin on sampled immediate reversals at 900 mm. [R01 archive](../../integration/historical-candidates/SEA/R01/) |
| Fresh slicing and physical trials | NOT RUN | Machine-specific slicing, runner and hood fit, load retention, purchased hardware and physical running remain open. The model depicts two rigid hood states. |
| Baseline and release | BLOCKED | Owner approval and physical evidence are pending. |

## Reproduce locally

Run from the repository root with the pinned FreeCAD runtime. Use fresh output paths to preserve the retained candidate. Editing a hood length changes its shell geometry. Revalidate matching panels, hoops and stops after any design change. FCStd saves and STEP exports can carry timestamps.

```bash
source_dir=wagons/SEA/sources/R02
master="$source_dir/Native/BR_SEA_R02.FCStd"
archive=integration/historical-candidates/SEA/R01/BR_SEA_R01_Engineering_Candidate.zip
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh

"$runtime" "$source_dir/Source/build_native.py" --archive "$archive" --output "$scratch/native-build"
"$runtime" "$source_dir/Source/build_sea_manufacturing.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
"$runtime" "$source_dir/Source/check_hood_fit.py" "$master" "$source_dir/Verification/native_census.json" "$scratch/hood-fit.json"
"$runtime" "$source_dir/Source/render_native.py" "$master" "$scratch/views"
.venv/bin/python -m br_wagons regression --model SEA --report reports/sea-r02/regression.json
```

Run regression on a clean checkout. The first R02 pull request runs source integrity under the trusted base policy. SEA-specific CAD and manufacturing checks run locally against the proposed policy.
