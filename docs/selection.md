# Selective engineering regression

The selector reads committed Git objects. It validates the directories and dependency records in each registry before it classifies changes. The plan includes the candidate commit and tree, comparison commits, selected models and components, every selection reason, and paths that require owner review. A missing comparison, unknown path, ambiguous owner, invalid dependency, or cycle stops selection.

## Comparison rules

- Pull requests must supply the exact merge candidate, the trusted base commit and the proposed head commit. The candidate must have those two parents in that order. Selection combines the trusted-base-to-candidate diff and the merge-base-to-proposed-head diff.
- Pushes compare the event's before commit with the tested commit and reject non-fast-forward ranges. For a new branch, use the merge base with the default branch. An initial push with no default branch compares against the empty tree.
- A manual selection can target a wagon, a specific component revision and its dependants, an explicit comparison range, or the entire fleet.
- Renames are checked at both their old and new paths. Model removal requires infrastructure validation and appears separately in the report because the candidate no longer contains the model.
- Documentation-only changes under recognised documentation paths, including Markdown under `.agents/skills/`, need lightweight checks. Shared runtime, verification, schema and dependency-toolchain changes select the entire applicable fleet. Selector and workflow edits require infrastructure checks.

## Registry contract

`registry/models.json` lists wagon identifiers and their exact, case-sensitive `wagons/<model>` roots. `registry/dependencies.json` lists component revisions and the dependencies of every registered model and component. A component identifier takes the form `<name>/R01`, with its directory under `shared/<category>/<name>/R01`. Component statuses are `candidate` and `approved`. Unused owners still need an explicit empty dependency list.

```json
{
  "components": {
    "SPA_Shildon/R01": {
      "path": "shared/underframes/SPA_Shildon/R01",
      "status": "candidate"
    }
  },
  "requires": {
    "SPA": ["SPA_Shildon/R01"],
    "SPA_Shildon/R01": []
  }
}
```

Dependants are calculated from the trees on both sides of the comparison. Removing a dependency in the same change therefore cannot hide a model affected by changes to the previously used revision. An approved revision's content, location, status and dependency pins are immutable. An approved component can depend only on approved revisions.

## Test evidence

Run `python -m pytest tests/selection`. The fixtures create independent Git repositories. They include the following outcomes.

| Change from the before commit to the after commit | Selected models | Selected components | Other checks |
| --- | --- | --- | --- |
| SPA native source changed | SPA | None | — |
| SKA tests and VDA manufacturing changed | SKA, VDA | None | — |
| SPA_Shildon/R01 changed | SKA, SPA | SPA_Shildon/R01 | — |
| Wheel_25/R01 changed beneath SPA_Shildon/R01 | SKA, SPA | SPA_Shildon/R01, Wheel_25/R01 | — |
| SPA_Shildon/R02 registered and unused | None | SPA_Shildon/R02 | Infrastructure |
| SPA adopts SPA_Shildon/R02 | SPA | SPA_Shildon/R02 | Infrastructure |
| Documentation only | None | None | Lightweight |
| Workflow only | None | None | Infrastructure |

Negative fixtures cover missing and shallow history, stale merge parents, unknown paths, unregistered models, circular or unpinned dependencies, duplicate registry keys, a registry symlink, reassigned ownership, and edits to an approved component. Fixture selection is distinct from native CAD verification of migrated wagon assets.

To reproduce the scope checks with independent before-and-after commits, run these fixtures. Each fixture checks the complete selected set, including that unrelated wagons are absent.

```sh
python -m pytest -q tests/selection -k 'one_wagon or transitive_dependencies or documentation or infrastructure_scope'
```

To inspect a committed comparison in the real repository, supply its before and after commits explicitly.

```sh
python -m br_wagons affected --base "$BEFORE_COMMIT" --head "$AFTER_COMMIT"
```

Inspect `base`, `head`, and `tree` to confirm the comparison identity. The model and component dictionaries give exact matrix targets and reasons. A documentation-only plan has empty target dictionaries and `documentation: true`. The aggregate check still requires its lightweight verification result.

## Hosted SPA dispatch

[SPA-only run 48967300093](https://github.com/Richard-Gnitnub/BR-Wagons/actions/runs/48967300093) selected SPA for
`manual wagon request` at commit `343a98887fba2e1de01e9432f23be89a272870e4`, tree
`5dd290254b20a9fc1a14aa1ef11f369c058f0c59`. GitHub ran the SPA job and the lightweight evidence job.
Both receipts passed. The direct and transitive dependency fixtures above exercise component-triggered selection.
