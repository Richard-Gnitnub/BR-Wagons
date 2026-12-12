# Regenerate and verify BDA R01

The driver scripts require a Python interpreter linked to the installed FreeCAD modules and stock workbenches. The recorded runtime is FreeCAD 1.1.4. For an existing Flatpak installation, use the bundled `source/flatpak-freecad.sh` script. For another installation, use its FreeCAD-enabled Python. No app download or install is part of regeneration.

Run from the extracted project root. Use a new build directory to preserve the delivered master and reports.

```sh
source/flatpak-freecad.sh source/build_bda.py --output new-build --gui
source/flatpak-freecad.sh source/verify_native.py new-build
source/flatpak-freecad.sh source/verify_bogie.py new-build/native/BR_BDA_R01.FCStd
source/flatpak-freecad.sh source/verify_winch.py new-build
source/flatpak-freecad.sh source/verify_fixed_fits.py new-build
source/flatpak-freecad.sh source/export_bda.py --help
source/flatpak-freecad.sh source/verify_native_swing.py --help
python3 source/running_geometry.py --help
```

For FreeCAD's graphical Python console, set the project source folder as an import path, import `build_bda` and call `build_bda.build(Path('new-build'))`. Load and inspect the opening arrangement. The source is needed to regenerate the whole document, while the saved FreeCAD expressions support ordinary edits without custom proxies. Some dense cosmetic modules and two gauge coupons use fixed analytic solids. Their shapes can be replaced or re-authored from Python. Their occurrences and driving attachment datums are editable in FreeCAD.

Enter negative yaw as a spreadsheet formula, for example `=-9.117 deg` for an inboard bogie swing. FreeCAD treats a leading-minus quantity as text if entered without the equals sign.

The export program creates a scene manifest from the exact saved component definitions and placements. To recreate the renders, point Blender at that manifest.

```sh
blender -b --python-exit-code 1 --python source/render_bda.py -- render /path/to/render_input/scenes.json /path/to/raw
python3 source/render_bda.py finish /path/to/render_input/scenes.json /path/to/raw /path/to/views
```

The guide requires ReportLab and Pillow. The finishing artwork requires PyCairo and Nimbus Sans Narrow Bold. Use `source/guide_facts.json` for the final documented values and the provided artwork placement CSV for the dimensions. Geometry and count comparisons establish reproducibility. FCStd writer metadata and export time stamps can vary between builds.
