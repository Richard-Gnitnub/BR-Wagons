# BR-Wagons engineering instructions

Richard-Gnitnub owns requirements, baseline approval, release and repository governance. Use a feature branch.
Never approve or merge your own work. Escalate changes to approved requirements, tolerances, verification rules,
baseline acceptance or governance. Record the owner decision and its evidence before applying it. Read
[project state](PROJECT_STATE.md), [control parity](docs/control-parity.md) and
[GitHub governance](docs/github-governance.md) at the start of each session.

For each model iteration:

1. Inspect Git status, remotes and the current branch. Preserve unrelated work.
2. Read the wagon's project state, requirements, evidence and engineering decisions.
3. Identify the trusted approved baseline and record its exact identity. Record BLOCKED if none is approved.
4. Define the permitted model and revision scope before editing.
5. Resolve direct and transitive component revisions.
6. Run existing relevant checks and retain the report.
7. Make the engineering change in a successor revision. Preserve original source and approved baseline bytes.
8. Add semantic checks and isolated defect fixtures for new critical features.
9. Repeat the affected checks using the same commands as CI. Verify the exact clean checkout.
10. Record the engineering changes, evidence, statuses and limitations in the repository.
11. Submit the result for owner review by pull request.

Keep a physical trial distinct from digital CAD and manufacturing verification. An archived slice is historical
evidence. Validate actual printable instances and output geometry. Preserve permanent requirement IDs and source
hashes. Never reseal a changed baseline for a passing result. Use PASS, FAIL, BLOCKED, NOT RUN and NOT APPLICABLE.
Use individual model tags only after release approval. Routine model iterations run the affected regressions.
