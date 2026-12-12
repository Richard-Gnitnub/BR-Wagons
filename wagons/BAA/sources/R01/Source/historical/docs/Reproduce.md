# Build and verify

The native FreeCAD master contains the dimensions, profiles and operations. Editing and recompute use stock FreeCAD. The scripts below rebuild the model and exchange files when required.

Dependencies used for this release were FreeCAD 1.1.4 with Part, Sketcher, Spreadsheet and MeshPart, Blender 5.3 for rendering and Python 3 with Pillow, ReportLab and fontTools for artwork and documentation. Run the FreeCAD-dependent scripts with Python matching the FreeCAD build ABI and its `FreeCAD.so` module on the import path. Run `--help` for path overrides.

```sh
python-with-freecad source/build_baa.py --output /path/to/BR_BAA_R01 --gui
python-with-freecad source/build_baa.py --output /tmp/baa-independent
python-with-freecad source/verify_native.py --regenerated /tmp/baa-independent/native/BR_BAA_R01.FCStd
python-with-freecad source/export_baa.py --help
python-with-freecad source/render_baa.py --help
python3 source/running.py --help
python-with-freecad source/verify_native_running.py --help
python3 source/build_manufacturing.py --help
python3 source/build_guide.py --help
```

The release marks display at 0.01% deviation and 5° angular deflection. The release mesh uses 0.01 mm absolute deviation and 5° angular tolerance with relative mode off. Separate camera renders are generated from the delivered native geometry. File hashes can change when FreeCAD or Blender records different metadata. The regeneration report compares component geometry after reopening the independent build.

For a Flatpak launch, the interpreter and FreeCAD libraries must share the same Flatpak runtime. An installed GUI session can execute the build script using its bundled interpreter. Use `--gui` only where `FreeCADGui` can initialise and save the native ViewProvider properties. GUI view and model geometry are otherwise independent.
