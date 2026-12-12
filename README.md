# BR-Wagons

Independent engineering projects for British Rail wagon models. Each wagon owns its requirements, revision, native
CAD, manufacturing evidence and release status. Shared components use exact, separately governed revisions.

## Workstation

Open the checkout in PyCharm. Set the project interpreter to `.venv/bin/python`. Shared configurations are in
`.run/`. Linux uses CPython 3.12.3 and the two Class-97302 Flatpak commits for FreeCAD. The CAD runtime has an
independent Python and is validated separately. The setup script requires uv. Install the pinned FreeCAD runtime
with `engineering/runtime/install_ci_runtime.sh` if it is missing.

```bash
scripts/setup-env.sh
. .venv/bin/activate
python -m br_wagons doctor
python -m br_wagons list
python -m br_wagons affected
python -m br_wagons regression --model SPA --report reports/spa.json
python -m br_wagons regression --affected
python -m br_wagons manufacture --model SPA
python -m br_wagons traceability --model SPA
python -m br_wagons baseline --model SPA
python -m br_wagons release --model SPA
python -m br_wagons quality
```

Supply `--base <commit>` to `affected` or `regression --affected` to compare an explicit Git range. Run full-fleet
regression manually with `python -m br_wagons regression --all`. Reports require a clean checkout. Use a new
report filename under the ignored `reports/` directory to retain commit-bound results and worker logs.

Read [verification controls](docs/control-parity.md), [selector rules and demonstrations](docs/selection.md),
[release control](docs/release-control.md), [governance](docs/github-governance.md) and [Wagon Family Reference integration](integration/README.md).
See [project state](PROJECT_STATE.md) for current readiness.

Historical revision inventory files record import identity. Approved baseline acceptance requires owner evidence.
A digital check can pass while approval, slicing or physical evidence remains open.
