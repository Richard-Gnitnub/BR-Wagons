# BR-Wagons project state

The repository records six original R01 deliveries and a partial BBA R01 recovery. SPA is the reference for native
CAD, manufacturing and engineering traceability. The [migration register](docs/migration-register.md) reconciles
every record in the live Wagon Family Reference v14 catalogue.

| Area | State | Evidence |
| --- | --- | --- |
| Local Python, PyCharm and FreeCAD | PASS | PyCharm 2026.3 loads BR-Wagons and associates its CPython 3.12.3 venv. `br_wagons doctor` verifies the separate pinned FreeCAD runtime. |
| Selector and aggregate gate | PASS locally | Git fixtures exercise scoped wagon changes, revision dependencies and adverse worker outcomes. See [selection](docs/selection.md). |
| SPA native and manufacturing geometry | PASS within check scope | Independent native readback and rebuild, live STEP, STL and actual printable 3MF instance checks. See [control parity](docs/control-parity.md). |
| SPA fresh FDM slicing | FAIL on original tray | Bambu rejects the original X1C tray placement. A disposable arranged diagnostic passes. |
| Other model semantics | BLOCKED | Historical imports have integrity checks. Model-specific contracts and fresh verification remain outstanding. |
| Shared component adoption | BLOCKED | No independently qualified shared revision. Historical donor copies remain with their source packs. |
| GitHub governance | BLOCKED | GitHub returns 403 for private rulesets and branch protection. See [governance](docs/github-governance.md). |
| Baseline, physical evidence and release | BLOCKED | Awaiting independently approved baseline and physical trials for each model. |

Internal catalogue links establish delivery identity. Source availability and historical evidence remain distinct.
No model release tags have been assigned. The [integration notes](integration/README.md) preserve the future path
to the Engineering Regression Framework and the Wagon Family Reference.
