# Baseline and release control

Use the independently reviewed `main` policy checkout when verifying another checkout. In GitHub Actions, the
trusted base supplies the executor and policy. Keep import and established baseline source bytes immutable. To
develop changed CAD or approval criteria, create a successor revision and retain the older revision's entire record.

A model baseline approval lives in `baselines/approval.json`. It is an owner-reviewed record containing the
`revision` plus SHA-256 of its `manifest.json` and `manufacturing.json`. The checker verifies the retained approved
inventory against both that trusted record and current files. A new candidate with a different revision remains
blocked for an owner-reviewed comparison.

Record physical trials in `requirements/physical/<revision>.json`. Bind the model, revision and source-manifest
SHA-256. Record the owner in `approved_by`. The `requirements` field maps every physical requirement ID to a
`status` and an `evidence` map. Map every evidence path relative to the wagon to its SHA-256. Record actual
hardware, printers, materials, route and acceptance evidence in the referenced files.

A release requires independent approval in `baselines/releases/<revision>.json`. Record `schema` 1, `model`,
`revision`, `approved_by`, `source_manifest_sha256`, `approved_baseline`, `physical_validation_sha256` and
`requirements_sha256`. Use the trusted checkout for approval and physical records. The exact checked-out tree
must pass source and manufacturing integrity, native checks, manufacturing checks, traceability and physical
validation. A verified release report binds the checked-out Git commit and tree. The owner controls tags and
release publication. No historic imports carry any of these approvals.

Use the baseline and release commands to find missing evidence. A blocked version can still serve as a historical
candidate. Ordinary CAD, slicing and fit decisions stay on the model's engineering issue or pull request.
