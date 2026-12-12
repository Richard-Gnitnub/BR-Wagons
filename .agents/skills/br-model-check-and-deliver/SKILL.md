---
name: br-model-check-and-deliver
description: Inspect a BR modelling change, verify affected exports or prepare print files. Use for CAD, fit, slicer and bench evidence before handoff.
---

# BR model checks and delivery

Read the [project profile](../PROJECT_PROFILE.md). Use the affected parts, interfaces and existing repo checks to choose the scope.

| Change | Checks |
| --- | --- |
| Appearance or documentation | Inspect the changed output in context. Recompute, save and reopen if CAD changed. Refresh any view or instruction affected by the change. |
| Fit, motion or structural geometry | Check the named dimensions, mating parts, walls and intended clearances. Inspect travel, articulation or hardware access where relevant. Verify the affected exports against those dimensions and features. |
| Print preparation or release | Check the actual delivered files and print job, and run the applicable repository release checks. Compare the specified part and plate inventories with the files being delivered. |

- Open the actual outputs using the receiving tool where practical. Check scale, part count, orientation and placements. For solids, check validity and critical features. For meshes, inspect watertightness, stray fragments and preservation of small openings, walls and edges. Check that the intended part instances reach the assembled print plate.
- In the intended slicer, inspect the actual plate, process settings and layers around critical walls, holes and joints. Check orientation, supports and access for cleanup. Use a small fit specimen for an unproven critical interface when it can answer the question before a full print.
- Record CAD and export checks, slicer evidence, and physical results as separate outcomes. Tie each to the tested revision and files. For a physical trial, record the material, process, mating hardware, measurements and result. Mark missing evidence as unrun or blocked with the reason. Claim print, fit or running success only with physical evidence.
- Update the affected previews, instructions and short change record. Use SVG for markings, overlays or CAD templates when useful. Use actual model geometry for presentation views. Add drawings, bench sheets or assembly guides when they help the task. Use the publication workflow only when website work is requested.
