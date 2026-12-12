---
name: br-model-workflow
description: Start, resume or hand over one BR modelling task. Find its editable source, preserve the baseline and record the result and next action.
---

# BR model workflow

1. Read the repository and any scoped `AGENTS.md`, then open the [project profile](../PROJECT_PROFILE.md) and the relevant current-state entry. Check the branch, commit and working tree. Preserve unrelated work.
2. Identify the prototype, scale, selected model or module, revision and editable source. Distinguish the preserved delivery, development master or generator, and any copied solids, reference geometry or manufacturing files. For resumed work, check that the paths and results recorded in state still match the checkout.
3. Pick one bounded task and define the expected result, affected interfaces and checks. Read the relevant drawings, measurements, prototype notes and model instructions. Record material uncertainties. Keep donor identity, revision and the reused geometry where needed to explain or reproduce a part.
4. Start from the existing editable source on a feature branch. Retain the last useful model and keep preserved deliveries intact. Use [br-freecad-modelling](../br-freecad-modelling/SKILL.md) for geometry and [br-model-check-and-deliver](../br-model-check-and-deliver/SKILL.md) to inspect the result and its outputs.
5. Update the existing state or model record named in the profile. Record the resulting revision and files, checks and outcomes, unresolved issues, and the next concrete action. Link to reports or the pull request where useful. Keep a pending physical trial visible while continuing unrelated work.

Use the repository's runtime and diagnostics when a specific failure warrants them. For repeated failures, isolate a small reproduction and record the first failing step. Measure performance before changing a slow path. Reuse existing tooling when automation saves repeat work.
