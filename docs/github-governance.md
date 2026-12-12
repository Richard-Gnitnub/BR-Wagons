# GitHub governance and the wagon regression gate

BR-Wagons is public. Work on a feature branch and open a pull request to `main`. GitHub requires the branch
to be up to date, review conversations to be resolved and **Aggregate wagon-regression evidence** to pass.
The required check is sourced from GitHub Actions. Protection applies to administrators and blocks force pushes
and branch deletion. The owner can handle and merge owner-authored pull requests. [Branch protection settings](https://github.com/Richard-Gnitnub/BR-Wagons/settings/branches)

## Selection and evidence

The [workflow](../.github/workflows/wagon-regression.yml) runs on pull requests, pushes to `main` and manual
dispatch. On a pull request, GitHub reads the workflow from the proposed merge. The workflow checks out the
exact base commit for the selector, engineering policy, tests and workers. It verifies that the tested merge
commit and its two parents match the event. Review workflow changes as part of the pull request and run proposed
verification code and tests locally on the exact candidate before approval.

The workflow uses a read-only contents token for checkout and Git fetches and needs no repository secrets.
Verification runs on GitHub-hosted
runners with credentials removed from checkout, and the native worker receives a clean working directory and
scrubbed environment. Workers accept candidate paths and regular Git blobs as scoped data and retain a blob
inventory. Native preflight validates the expected object inventory and property types before FreeCAD opens
the document. Use the [selection guide](selection.md) for scope and [baseline and release controls](release-control.md)
for release evidence.

Every matrix includes a lightweight job. Documentation changes can complete without FreeCAD. The aggregate
requires successful selection, successful matrix execution and a passing receipt for each planned entry.
Receipts bind the candidate commit and tree, the policy commit, scope reasons and run attempt. GitHub Actions
retains the artifacts for 30 days. Rerun the whole workflow to produce a complete set of receipts after a failure.

Manual dispatch can select a wagon, a component revision and its dependants, the affected range or the full fleet.
Physical validation stays in the wagon's release evidence.
