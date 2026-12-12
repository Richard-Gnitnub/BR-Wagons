---
name: br-freecad-modelling
description: Construct or change editable multipart FreeCAD geometry. Use for native features, dimensions, fit, layout, donor reuse, recompute and saved-model checks.
---

# BR FreeCAD modelling

- Follow the editable route and native runtime in the [project profile](../PROJECT_PROFILE.md). Use the existing generator or document editing route where it owns the geometry. Keep the editable multipart FCStd master as the primary CAD deliverable. Retain copied solids and reference geometry where they support fit or inspection. Label their role and source.
- Establish the prototype, scale, track standard and model datums that govern the task. Use dimensioned drawings, measured parts or calibrated references for critical dimensions. Use photos to check visible form. Record provisional values and their basis. Generated imagery can illustrate appearance. Verify dimensions and fit from measurements and the actual parts.
- Use named dimensions or expressions with explicit units, stable planes and semantic feature names. Keep mating parts separate and place them from shared datums. Define fit allowance as radial, per-side or total. Set fit allowance for the material and process. Set kernel and mesh tolerances for geometry and approximation.
- Build load-bearing features, seats and openings before cosmetic detail. Check intermediate wires and solids around sensitive booleans, lofts or fillets. Check retained wall thickness, expected solid count and volume, unintended overlap, and movement or tool access at the affected interfaces. Reference stable construction geometry when possible. Inspect the dependency and selection when a change touches generated faces or edges.
- For a Python builder or proxy, follow local style. Keep measured inputs and calculated geometry traceable. Keep recompute deterministic and verify that the needed module imports after reopening the document.
- Change one representative parameter on a working copy when editing parametric construction. Recompute and verify dependent dimensions and clearances. Restore the intended value, recompute, save, close and reopen. Verify the restored features, links and proxies in the intended native runtime.
- Compare views of the actual saved model with the previous revision and relevant prototype references. Choose views that show the change, such as a section through a joint, an underside view, or an exploded assembly. Check dimensions directly when appearance alone cannot establish them.
