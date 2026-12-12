# BR-Wagons project state

The tooling bootstrap establishes trusted verification policy for the import pull request. The engineering fleet,
migration register and first historical model data belong to the import branch until owner review.

| Area | State | Evidence |
| --- | --- | --- |
| Primary Python and FreeCAD | PASS locally | `python -m br_wagons doctor` checks pinned identities |
| Selector | Automated fixtures | [Selection rules](docs/selection.md) |
| Engineering verification | Candidate policy | [Control parity](docs/control-parity.md) |
| GitHub governance | BLOCKED | Private repository plan returns HTTP 403 for protection and rulesets |
| Engineering approval and release | BLOCKED | Owner-approved baseline and physical evidence required per model |

The live Engineering Regression Framework repository at `45b557924c6dfeca7327b28b72f3a9e8d2614fb1` contains a
specification integrity harness. It supplies no approved engineering engine. See [integration](integration/README.md)
for how a future reviewed engine can replace the adapter boundary.
