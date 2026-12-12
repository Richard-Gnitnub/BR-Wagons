# BR-Wagons modelling instructions

Inspect Git status and use a feature branch. Pick one wagon and one task from the [fleet state](PROJECT_STATE.md) and the wagon's own records. Preserve unrelated work.

Use [br-model-workflow](.agents/skills/br-model-workflow/SKILL.md) to start, resume or hand over work. Use [br-freecad-modelling](.agents/skills/br-freecad-modelling/SKILL.md) for geometry and [br-model-check-and-deliver](.agents/skills/br-model-check-and-deliver/SKILL.md) for checks or manufacturing files. The [project profile](.agents/skills/PROJECT_PROFILE.md) points to the editable model, build route and verification appropriate to the task.

Preserve original deliveries and approved baseline bytes. Keep changes in a successor revision, record exact dependencies and retain applicable requirement IDs and evidence. Run the selected or affected checks from a clean checkout and record results and the next task in the wagon's state. Physical validation has its own evidence. Follow [release controls](docs/release-control.md) for approved baselines, physical validation and individual model tags.

Submit a pull request to protected `main`. Keep it current with `main`, resolve conversations and pass **Aggregate wagon-regression evidence**. Richard-Gnitnub reviews and merges agent work and controls baseline and release approvals. GitHub permits the owner to merge an owner-authored pull request when its checks pass and conversations are resolved. See [GitHub governance](docs/github-governance.md).
