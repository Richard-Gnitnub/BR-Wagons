BR BBA R01 — PRESERVED PRESENTATION VERIFICATION EVIDENCE

These are verification inputs and measurements, not production CAD to print or
edit. Use BR_BBA_R01.FCStd at the project root as the delivered model.

The unaltered raw checkpoint failed because it compared placement-only trial
volumes with a baseline taken before a preceding geometry-edit/restoration
trial. It contains the actual immediate before/during presentation signatures:
all 108 match exactly. The executed checker is preserved with its genuine hash.

The exact edited native is retained as edited_trial_native.FCStd. Its four
presentation settings remain changed intentionally; its geometry inputs had
already been restored when it was saved. The restoration worker opens the
hash-identical working copy, restores the presentation inputs, and performs the
actual save/close/reopen check on a separate restored copy.

The coil BREP extracts come directly from the original and edited native ZIP
members. diagnose_coils.py measured validity, topology, optimal bounds, volume,
common material, cuts in both directions and symmetric difference. The two
volume drifts arose before presentation; native Booleans resolve no material
difference. See coil_geometry_comparison.json and coil_tolerance_properties.json.

source/reassess_native_presentation.py authenticates these inputs, derives the
corrected checkpoint from the unchanged measured signatures and writes the
separate methodology/provenance record. It does not rerun or edit the model.
If the transient working native has been removed after completed aggregation,
the reassessment utility reads the exact retained native here instead.

The original FAIL remains evidence of the checker defect. The corrected
assessment and actual restoration execution have distinct hashes and records.
Physical tests remain NOT RUN.
