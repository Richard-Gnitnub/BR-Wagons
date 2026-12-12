# BR-Wagons project state

All 25 model records in the live Wagon Family Reference v14 catalogue have an original delivery in this checkout.
The [migration register](docs/migration-register.md) links each model to its source identity and outstanding scope.
The native candidates for [FPA](wagons/FPA/), [SHA](wagons/SHA/), [ZAA Pike](wagons/ZAA_PIKE/) and [SEA](wagons/SEA/)
use separately retained R01 archives. The SEA archive was recovered and verified against its original checksum.
The [HFA 358764 R01 native candidate](wagons/HFA/) derives from the retained HAA R02 donor.
The [ZCA Seahare 460165 R01 native candidate](wagons/ZCA_SEAHARE/) derives from the same-lot Pike R02 donor.
The [Hays TEA STL 85706 R02 native candidate](wagons/TEA_HAYS/) refines the access gear, bogies and tank profile against BR diagram TE004A and the dated photographs.
The [Thames Board OTA-C 112380 T02 native candidate](wagons/OTA_C/) has an original underframe and an empty nine-position body based on OT001C.

| Area | State | Evidence |
| --- | --- | --- |
| Local Python, PyCharm and FreeCAD | PASS | PyCharm 2026.3 loads BR-Wagons with the CPython 3.12.3 project venv. `br_wagons doctor` verifies the separate FreeCAD 1.1.4, OCCT 7.8.1 and Python 3.13.16. |
| Selective regression | Available | Git fixtures cover model ownership, revision dependencies and adverse matrix outcomes. See [selection](docs/selection.md). |
| SPA native and manufacturing geometry | PASS within check scope | Independent native readback and rebuild, actual STL and 3MF build geometry. See [control parity](docs/control-parity.md). |
| SPA original fresh FDM coupon slicing | FAIL | Bambu Studio rejects the original X1C layout. A disposable rearrangement passes the local toolpath screen. |
| FPA R02 native and manufacturing geometry | PASS within check scope | Native readback, parameter edits, geometry checks and three STEP, ten STL and two 3MF outputs. [FPA project state](wagons/FPA/PROJECT_STATE.md) |
| SHA R02 native and manufacturing geometry | PASS within check scope | SH003A datums, native coil lift screen, and geometry checks for two STEP, 78 STL and five 3MF outputs. [SHA project state](wagons/SHA/PROJECT_STATE.md) |
| ZAA Pike R02 native and manufacturing geometry | PASS within check scope | SP020A datums, native load insertion, and geometry checks for four STEP, 74 STL and seven 3MF outputs. [Pike project state](wagons/ZAA_PIKE/PROJECT_STATE.md) |
| SEA R02 native and manufacturing geometry | PASS within check scope | Rebuilt hood lofts, native lift screens, and geometry checks for two STEP, 114 STL and eight 3MF outputs. [SEA project state](wagons/SEA/PROJECT_STATE.md) |
| HFA R01 native and manufacturing geometry | PASS within check scope | Pinned donor geometry, editable canopy, aperture and seat checks, and native-derived STEP, resin STL and 3MF outputs. [HFA project state](wagons/HFA/PROJECT_STATE.md) |
| ZCA Seahare R01 native and manufacturing geometry | PASS within check scope | Editable fixed sides, plain-floor check, same-lot donor comparison, and native-derived STEP, STL and 3MF outputs. [Seahare project state](wagons/ZCA_SEAHARE/PROJECT_STATE.md) |
| Hays TEA R02 native and manufacturing geometry | PASS within check scope | Revised body and underframe, sampled bogie movement, and geometry checks for one STEP, 23 STLs and six 3MFs. [Hays project state](wagons/TEA_HAYS/PROJECT_STATE.md) |
| OTA-C T02 native and manufacturing geometry | PASS within check scope | OT001C datums, sampled rocker travel and native-derived STEP, 35 STLs and two 3MF layouts. [OTA-C project state](wagons/OTA_C/PROJECT_STATE.md) |
| Other model semantics | BLOCKED | Imported byte integrity is checked. BBA also passed native open and recompute. Remaining model-specific verification contracts are outstanding. |
| Shared component adoption | BLOCKED | Candidate R01 print profile registered. Wagon adoption and mechanical component qualification remain outstanding. |
| GitHub main protection | Enabled | Pull requests require current-base aggregate regression and resolved conversations. See [governance](docs/github-governance.md). |
| Physical validation and releases | BLOCKED | Approvals and actual trial evidence are outstanding per wagon. See [release controls](docs/release-control.md). |

The [integration notes](integration/README.md) preserve the route to the Engineering Regression Framework and the
internal Wagon Family Reference. Use independent model release tags after owner approval.

Use the [modelling workflow](AGENTS.md) and the selected wagon's project state for the next iteration. The latest
OTA-C T02 candidate still needs a bearing decision and a focused axle-cartridge fit trial. The
[OTA-C project state](wagons/OTA_C/PROJECT_STATE.md) links the native model, fit evidence and export commands.
