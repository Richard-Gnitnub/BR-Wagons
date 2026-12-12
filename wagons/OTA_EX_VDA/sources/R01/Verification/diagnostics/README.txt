SUPERSEDED INDEPENDENT VERIFICATION RECORDS

These files preserve intermediate candidate results and verifier diagnostics.
They are not the acceptance reports for the final delivered native file.
The current reports are one directory above this folder:
  independent_baseline.json
  independent_edits.json
  independent_reuse.json
Each current report records the exact master SHA-256 and verifier SHA-256.

Issues investigated and resolved during development

1. Initial local solid/line Boolean section probing stopped the FreeCAD Python
   runtime without a Python traceback. The verifier now uses actual trimmed
   planar-face coordinates, vertex-to-face distances and native cylindrical
   bore radii. This checks explicit local samples and does not claim a global
   minimum wall-thickness analysis.

2. The first parameter restoration attempt used Spreadsheet.get(), which
   returned a Quantity. Spreadsheet.set() requires input text. The verifier
   now preserves and restores getContents() exactly. A new isolated trial copy
   replaced that unsuccessful trial. The delivered master was never saved by
   the independent verifier.

3. Early native interference checks identified a distributor/floor clash and
   lamp-bracket/end clashes. Native modelling operations removed the conflicts.
   Tiny remaining lamp intersections with projecting end details were removed
   with native cuts against the actual end geometry. No export-mesh repair was
   used to hide any native defect.

4. The prototype photograph audit changed the visible end to one central
   stiffener and changed the near-side handbrake lever pose. Final independent
   phases were repeated after these geometry changes.

5. Extending the bought-hardware scope exposed air-wire intersections with the
   new floor ribs, both disc-pack mounting regions and the inferred distributor.
   Native clearance cuts establish 0.10 mm radial clearance. The disc packs are
   consequently recorded as modified donor components.

6. Review of the full assembly envelope found reel and number-panel projections
   beyond the 2692 mm published overall width. The reel mounts moved inwards
   and the number panel became flush. The final verifier measures the complete
   printable assembly envelope, including fittings, against 2692/76.2 mm.

Physical manufacture, fit, durability and running remain NOT RUN. Historical
or photographic uncertainty is addressed separately in the prototype record;
passing these digital checks does not certify an undocumented configuration.
