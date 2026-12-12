# BR SKA R01

SKA 460659, a British Rail ‘Coil O’ rod-coil carrier. Brierley Hill, 29 March 1989. OO, 1:76.2. The model uses the verified BR SPA R01 native master and British Rail diagram SK003A Issue 1. Paul Bartlett's dated photograph shows the empty wagon. The ten-coil lift-out unit uses a 2007 SPA loading photograph as an analogue.

## Open and edit

Open `cad/BR_SKA_R01.FCStd` in FreeCAD. It opens with the empty wagon displayed. Show **Optional load | lift-out rod coils** for the loaded state. To view the exploded assembly, hide the assembled wagon and optional load, then show **Exploded | hide assembled wagon first**. The display states link to the same component definitions.

Use **SKA conversion dimensions | edit yellow cells** for conversion fittings and print allowances. **SaddleLength** controls the continuous timber saddle rails. **BayPitch** controls deck aperture spacing. **CoilPitch** controls the spacing of the coils within each group. **KeyClear** sets total clearance on each axis of a saddle seat. **LocatorClear** sets diametral clearance at the load pins. Use **SPA donor chassis datums | OO millimetres** for the inherited running interfaces. Save a working copy before editing. X runs along the wagon, Y across it and Z up from rail top. The origin lies midway between the axles.

The model measures 150.787 mm over buffers and 82.940 mm between axles, matching SK003A at 1:76.2. The retained 0.90 mm resin end sheets leave 135.339 mm inside at deck height. The diagram's inside dimension scales to 136.982 mm.

| Folder | Contents |
| --- | --- |
| `cad/` | Native FreeCAD master with empty, loaded and exploded display states |
| `step/` | Empty and loaded neutral CAD assemblies |
| `stl/` and `3mf/` | Print-oriented parts and fit coupons in model millimetres |
| `renders/` | CAD views of the body, deck, load and running gear |
| `docs/` | Illustrated assembly guide and digital running assessment |
| `references/` | Prototype evidence, modelling standard and donor decisions |
| `source/` | Build, export and check scripts with inputs and verified SPA donor |
| `verification/` | Exact-file checks and physical trial worksheet |

## Print and trial

Use fine-detail resin for the visible parts and the Bambu X1C for the split carriers, mounts and swing arms. The 3MF plates store geometry and positions. Choose your process, material and supports in the slicer. Print the saddle seat and load locator coupons first. Check purchased wheelsets, bearings and coupling heads against the gauges in the guide. The paint remnants and reconstructed identity panel are display and decal references.

Bambu Studio read all six 3MF plates and sliced both X1C plates using a 0.2 mm nozzle, 0.08 mm layers and Generic PETG HF. Resin slicing and physical printing remain **NOT RUN**.

Lift the load vertically. Keep mating faces and load receivers clear of paint and adhesive during dry fitting. The guide covers assembly and fit. The export manifest records part orientations.

For SKA–SKA, SKA–SPA and SKA–SDA, the first digital candidates are 505 mm steady and 900 mm immediate reverse at 3.25 mm coupling reach. At 1.25 mm reach, the first candidate for both routes is 1,200 mm. Physical fit and running trials remain **NOT RUN**. See `docs/Digital_Running_Assessment.md` and `verification/physical_running_trials.csv` for the full matrix and trial records.

## Reproduce

Run from the unpacked project root. The wrappers use the installed Linux Flatpaks for FreeCAD, Blender and Bambu Studio. FreeCAD 1.1.4 with OpenCASCADE builds the master. DejaVu Sans Bold supplies the display lettering. The guide requires Python with Pillow and ReportLab. The PDF check also uses pypdf.

```sh
sha256sum -c SHA256SUMS.txt
rebuild=$(mktemp -d)
export SKA_FREECAD_PROFILE="$rebuild/freecad-profile"
QT_QPA_PLATFORM=offscreen source/run_freecad.sh source/build_ska.py "$rebuild" --gui
source/run_freecad.sh source/export_ska.py --root "$rebuild" --phase export
source/run_freecad.sh source/export_ska.py --root "$rebuild" --phase verify
python3 source/verify_3mf_ska.py --root "$rebuild"
python3 source/verify_slicer_ska.py --root "$rebuild"
source/run_freecad.sh source/export_ska.py --root "$rebuild" --phase scene --scene "$rebuild/scene.json"
source/run_blender.sh -b -t 6 --python-exit-code 1 -P source/render_ska.py -- \
  "$rebuild/scene.json" "$rebuild/renders" --native "$rebuild/cad/BR_SKA_R01.FCStd"
source/run_freecad.sh source/verify_ska_running_cad.py \
  --master "$rebuild/cad/BR_SKA_R01.FCStd" \
  --manifest "$rebuild/source/export_inputs.json" \
  --output "$rebuild/verification/native_running_datums.json"
python3 source/verify_ska_running.py \
  --master "$rebuild/cad/BR_SKA_R01.FCStd" --manifest "$rebuild/source/export_inputs.json" \
  --native "$rebuild/verification/native_running_datums.json" \
  --output "$rebuild/verification/running_verification.json"
mkdir -p "$rebuild/docs"
python3 source/document_ska_running.py \
  --input "$rebuild/verification/running_verification.json" \
  --report "$rebuild/docs/Digital_Running_Assessment.md" \
  --trials "$rebuild/verification/physical_running_trials.csv"
python3 source/make_assembly_guide.py "$rebuild" --content source/assembly_guide_content.json
```

Reopen and compare the release against the independent build in a temporary working copy. The verifier writes its new result inside that copy.

```sh
witness=$(mktemp -d)
mkdir -p "$witness/cad" "$witness/source" "$witness/verification"
cp cad/BR_SKA_R01.FCStd "$witness/cad/"
cp source/export_inputs.json source/SPA_R01_Donor.FCStd source/spa_donor_manifest.json "$witness/source/"
cp verification/donor_conversion.json "$witness/verification/"
QT_QPA_PLATFORM=offscreen source/run_freecad.sh source/verify_native_ska.py "$witness" "$rebuild" --gui
```

The verifier checks component geometry, interfaces and representative edits. The checksums identify the exact release files. A fresh native save may have different container metadata.
