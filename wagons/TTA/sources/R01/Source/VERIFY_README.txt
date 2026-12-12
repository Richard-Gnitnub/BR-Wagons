Independent verification scripts
===============================

Run these commands from the extracted TTA_TT077A_R01 package directory.
All project inputs are command-line arguments; no original workspace path is
required. The scripts never overwrite the delivered CAD file.

Native geometry, links, recompute, STEP readback and assembly contact:

  /usr/bin/python3 source/verify_native.py CAD/TTA_TT077A_R01.FCStd evidence/components.json --output ../TTA_verification --step-directory STEP --interference

STL topology, orientation and native-volume comparison:

  python3 source/verify_stl.py . evidence/components.json ../TTA_verification/native_verification.json --output ../TTA_verification/stl_verification.json

The native script requires a Python interpreter compatible with an installed
FreeCAD. It adds /usr/lib/freecad/lib, the Linux library directory used for the
recorded checks. If your FreeCAD installation uses another directory, use its
compatible interpreter/module environment and amend that one library path.
The STL script requires NumPy. The CAD document itself opens normally in
FreeCAD and does not depend on either verifier or a custom Python proxy.

The native script writes a separate native_roundtrip.FCStd verification copy,
then edits and restores the copy. It records the unchanged input SHA-256 and
checks real source/link geometry, including internal vertex positions.
The STEP check preserves raw compound-volume values but compares the additive
sum of individual solid volumes. A narrowly exceeded numerical volume check
can pass only after both native-minus-STEP and STEP-minus-native Boolean
differences contain no solids and zero volume within the stated tolerance.

Assembly contact is deliberately reported separately from the native pass
flag. The nominal delivered model has one quantified static ramp-seat residue,
accepted in evidence/assembly_contact_acceptance.json. Its raw measurement is
retained in evidence/assembly_interferences.json. This acceptance
does not extend to a changed design without reviewing its new contact report.

Recorded reports contain the original absolute paths as provenance. Their
source and export hashes identify the checked bytes after extraction.
Neither verifier performs slicing, support validation, physical printing or
hardware fit testing.
