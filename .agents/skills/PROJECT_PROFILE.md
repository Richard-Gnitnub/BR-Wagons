# BR-Wagons project profile

## Select the editable route

Pick one wagon and one task. Use the [fleet state](../../PROJECT_STATE.md) or `python -m br_wagons list` to find the wagon. Read its `AGENTS.md`, `PROJECT_STATE.md` and `model.json`. Confirm the active revision, the master path, applicable prototype evidence and the exact donor or shared component revisions used by the affected parts. Read the [migration register](../../docs/migration-register.md) when tracing an imported delivery.

The model record identifies the master under `wagons/<model>/sources/<revision>/`. Use the selected wagon's documented builder or editable FreeCAD features. Check the feature tree before treating a retained solid as editable construction. Keep source archives, manifests and established baseline bytes intact. For a geometry change, work in a successor revision with separate native, source, manufacturing, view and verification folders. Use the [wagon starter](../../templates/wagon/README.md) for a new wagon and register its exact dependencies using the [existing registry rules](../../docs/selection.md#registry-contract).

### OTA-C 112380 T02 example

The [T01 inventory](../../wagons/OTA_C/baselines/T01/manifest.json) records the preserved archive. The [T02 master](../../wagons/OTA_C/sources/T02/Native/OTA_112380_T02.FCStd) is the current native candidate. [build_ota_t02.py](../../wagons/OTA_C/sources/T02/Source/build_ota_t02.py) assembles the editable [underframe](../../wagons/OTA_C/sources/T02/Source/underframe.py) and [body](../../wagons/OTA_C/sources/T02/Source/ota_body.py) with separate hardware envelopes. Confirm the affected dimensions against the [OTA-C prototype and underframe evidence](../../wagons/OTA_C/PROJECT_STATE.md).

For the next OTA-C fit task, compare bearing options on one removable axle cartridge and prepare a small specimen. Check its bearing seat, rocker clearance and wheelset travel with `check_fit.py` or focused measurements for the modified interface. Use the [OTA-C rebuild, export and inspection commands](../../wagons/OTA_C/PROJECT_STATE.md#reproduce). The fitted STEP includes bought hardware envelopes. Check the relevant printable STL and geometry-only 3MF against the master, then inspect the actual sliced specimen and its layers. Record bearing choice and measured fit after the trial. Keep the outstanding whole-wagon slice and running trial in the wagon state.

## Commands and checks

Run from the repository root. Use [CPython 3.12.3 in the project venv](../../docs/environment.md) and the pinned FreeCAD 1.1.4, OCCT 7.8.1 and FreeCAD Python 3.13.16. Run model builders through `engineering/runtime/freecad_runtime.sh` where the wagon instructions specify it.

```bash
bash scripts/setup-env.sh
. .venv/bin/activate
python -m br_wagons doctor
python -m br_wagons list
mkdir -p reports
report_dir=$(mktemp -d reports/workflow.XXXXXX)
python -m br_wagons regression --model OTA_C --report "$report_dir/ota-c.json"
```

Run commit-bound reports from a clean checkout and give each report a fresh path. Substitute the selected wagon ID. For an export-only check, use `python -m br_wagons manufacture --model OTA_C`. For shared or multi-wagon work, review `python -m br_wagons affected --base origin/main` and use `python -m br_wagons regression --affected --base origin/main`. See the [selector rules](../../docs/selection.md). Use `regression --all` for a fleet-affecting change or an explicit fleet review. Use [baseline and release controls](../../docs/release-control.md) when preparing an approved baseline or release.

For a proxy fault, start with the [historical native readback](../../integration/evidence/r01-native-smoke/README.md). For OCA T05 or archived OTA-C T01, inspect the FCStd XML on a disposable copy and identify the serialized proxy and its trusted source before attempting a native open. Keep unrelated candidates on their selected check path. For VBB R02 or VCA R01, separate the successful open from the recompute timeout. Isolate and diagnose the affected feature chain on a copy. Record unresolved faults in the selected wagon's state.

## Handoff

Use the wagon’s `PROJECT_STATE.md` for the active revision, named outputs, checks and results, open issues and next task. Record engineering changes in its existing `CHANGELOG.md` and use its `requirements/physical/` record where a physical trial is required. Keep digital geometry results, slice results and bench results separate.
