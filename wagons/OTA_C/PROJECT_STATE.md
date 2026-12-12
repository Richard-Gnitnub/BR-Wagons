# OTA-C 112380 project state

T02 is a fresh native design for the empty Thames Board carrier. The scope came from Target 57 on 14 July 1989. The dated subject is 112380 at Taynuilt on 30 August 1987. The 2012 close-up confirms the shield-shaped number casting, fasteners and 46-ton marking. The exact identity of the Target 57 carrier remains open. [Prototype evidence](research/prototype-evidence.md) · [Underframe evidence](research/underframe-evidence.md)

The original frame lattice, recessed and stepped solebars, long links, leaf springs, guides and circular axlebox caps follow the British Rail elevations and dated photographs. The two removable axle cartridges and their measured digital clearances are model engineering. The source recipes construct new native bodies and linkage. The original T01 archive, historically based on a private-use donor, remains an archival record. [Original T01 inventory](baselines/T01/manifest.json)

| Drawing datum | OO at 1:76.2 |
| --- | ---: |
| Over buffer faces | 150.787 mm |
| Over headstocks | 137.139 mm |
| Wheelbase | 82.940 mm |
| Floor above rail | 16.903 mm |
| End height above rail | 48.005 mm |
| Overall width across sockets | 34.396 mm |

The empty upper assembly has eighteen removable stakes, sixteen strap winches with toothed collars and through guides, and a notched plank deck. One visible handbrake uses an open guide and hanging link. Plank pitch, coating, fine sections and concealed air-brake routing remain unresolved. [Empty deck](sources/T02/Views/empty-deck.png) · [Solebar and casting](sources/T02/Views/solebar-detail.png)

| Area | Status | Evidence |
| --- | --- | --- |
| Native CAD | PASS | Pinned FreeCAD reopens and recomputes 472 native objects. A fresh rebuild matches all 38 definitions and both sets of 38 links. Isolated fixtures detected an omitted stake, blocked strap guide and undersized receiver. [Native rebuild](sources/T02/Verification/native-reproducibility.json) · [Native regression](sources/T02/Verification/native-verification.json) |
| Nominal fit and rocker | PASS within check scope | 703 fitted part pairs clear. The rocker and reference wheelset clear the tested longitudinal roll from −2° to +2° in 0.5° increments. A displaced stake was detected. The saved master opens with the 38 fitted instances visible. [Fit report](sources/T02/Verification/fit.json) |
| Fine features | PASS within check scope | Checked the stake registration, open winch passages and handbrake loop. [Through-guide and loop](sources/T02/Verification/through-guide-and-link.json) · [Printed features](sources/T02/Verification/printed-features.json) |
| Exports | PASS | A 38-solid fitted STEP includes three bought hardware envelopes. The 35 watertight STLs and two geometry-only 3MFs cover the printable parts. A second export reproduced all 38 outputs after normalising the STEP header timestamp. [Export verification](sources/T02/Verification/manufacturing-verification.json) · [Export replay](sources/T02/Verification/manufacturing-reproducibility.json) |
| Slicing and physical trials | NOT RUN | Machine settings, bearing choice, print fits and running remain trial work. |
| Baseline and release | BLOCKED | Owner approval and physical evidence remain outstanding. |

## Reproduce

Use the pinned FreeCAD runtime and a fresh output directory.

```bash
revision=wagons/OTA_C/sources/T02
scratch=$(mktemp -d)
runtime=engineering/runtime/freecad_runtime.sh
master="$revision/Native/OTA_112380_T02.FCStd"

"$runtime" "$revision/Source/build_ota_t02.py" "$scratch/native"
"$runtime" "$revision/Source/compare_native_rebuild.py" "$master" \
  "$scratch/native/OTA_112380_T02.FCStd" "$scratch/native-reproducibility.json"
"$runtime" "$revision/Source/check_fit.py" "$master" "$scratch/fit.json"
"$runtime" "$revision/Source/export_ota_t02.py" --repo "$PWD" --master "$master" --output "$scratch/exports"
"$runtime" "$revision/Source/verify_ota_print_features.py" --repo "$PWD" --master "$master" \
  --source "$scratch/exports" --report "$scratch/printed-features.json"
"$runtime" "$revision/Source/export_view_meshes.py" "$master" "$scratch/render-meshes"
.venv/bin/python -m br_wagons regression --model OTA_C --report reports/ota-c-t02/regression.json
```

Use Blender 5.3 to render the saved view meshes with the [render script](sources/T02/Source/render_ota.py). Run it in background mode and pass the mesh directory and a fresh output directory after `--`.

The proposed T02 native and manufacturing policy is checked against the exact clean candidate. The hosted workflow uses the existing trusted base policy. T01 is the active archive on that base and has no approved OTA-C semantic policy.
