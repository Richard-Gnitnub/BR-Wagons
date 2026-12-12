# Engineering guide and verification report

The `.html` files are editable, self-contained companions. Each PDF is printed from the corresponding HTML content with WeasyPrint. Project model views are embedded in the HTML; reference photographs are excluded.

Regenerate the reports after finishing the CAD, exports, measured verification and views:

```bash
python3 source/make_reports.py
```

For HTML alone, when WeasyPrint is unavailable:

```bash
python3 source/make_reports.py --html-only
```

Run the command from the project directory, or invoke the script by its absolute path. It locates the project from its own path. Python 3, WeasyPrint and a usable sans-serif font are build-time report dependencies. The tested report uses Nimbus Sans and Nimbus Sans Bold; ordinary FCStd editing does not depend on this report script.

Canonical report inputs live in `records/`: `prototype_record.json`, `manufacturing_plan.json`, `feature_inventory.csv`, `build_manifest.json`, `native_verification.json`, `export_verification.json`, `curve_assessment.json`, `geometry_layouts.json` and `donor_audit.json`. Missing verification records produce **NOT RUN**, never an assumed PASS. Generation also refreshes `parameter_inventory.csv`, `component_provenance.csv` and `manufacturing_brief.md`.

`report_generation.json` records the input and output hashes. PDF visual inspection is a separate operation: render the actual final PDFs, inspect every page for clipped or colliding text and figures, then retain the review result. A report-generation success does not add any historical, mechanical, export or physical certification.
