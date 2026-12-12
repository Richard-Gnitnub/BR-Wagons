# R02 native detail verification

The portable verifier is `source/check_r02_changes.py`. It reads the saved master in stock FreeCAD and tests an explicit disposable file copy; it never imports the construction helpers or saves the release file. It derives its release root from its own path. The default FreeCAD Python library location can be overridden with `--freecad-lib`.

The two final body trials used:

```sh
/usr/bin/python3 source/check_r02_changes.py --only RivetDiameter RecessWidth --reset-mode reopen
```

This mode deliberately closes the unsaved trial and reopens the unchanged copy between edits. It does not claim an ordinary reverse sheet edit on the final body graph. The default mode tests all three parameters and uses an ordinary reverse edit; it is available for a fuller independent repeat.

The optional earlier-version comparison first looks for a sibling `VBB_R01` directory. If absent, it uses `evidence/r01_fdm_baseline.json`, which contains the recorded validated metrics and exact diagnostic-input hashes. The report states which source was used. A missing earlier baseline does not prevent the native R02 parameter trials.

The retained handbrake trial is documented in `evidence/retained_handbrake_test.json`; its original saved shapes are included under `evidence/retained_handbrake/`. The final checker confirms zero added/missing BRep volume and the final linked definitions before retaining that earlier successful edit. This is explicitly distinguished from a new final-file handbrake parameter trial.

After exports are stable, the scoped FDM reconciliation uses:

```sh
/usr/bin/python3 source/check_r02_changes.py --fdm-only
```

That comparison does not perform new slicing. It verifies whether the six current FDM STL files match the exact previously sliced inputs and whether the native manufacturing metrics, print transforms and tessellation settings match. The original diagnostic used a generic 0.4 mm nozzle / 0.12 mm PLA profile, not a verified installed nozzle or a machine-qualified Bambu job.

## Observed final body trials

- **RivetDiameter 0.22 → 0.26 mm: PASS.** Native recompute 71.08 s; measurement/error checks 9.46 s; reopen reset 11.85 s; reset checks 2.30 s.
- **RecessWidth 3.8 → 4.0 mm: PASS.** Native recompute 76.38 s; measurement/error checks 28.18 s; reopen reset 13.09 s; reset checks 2.69 s.

These are wall times from the tested hosted FreeCAD runtime, not predictions for the user's computer. Initial open/recompute took 12.85 s; the complete targeted run took 231.28 s.

The report records the exact executed checker SHA256, native SHA256 before/after, measurements, feature-error states and reset method. The release file was unchanged.
