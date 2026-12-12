# Shared engineering components

Assign each reusable component an identity and a revision. Give every revision its own directory at
`shared/<category>/<component>/<revision>`, with `component.json`, `manifest.json`, `sources/` and evidence of
interface dimensions, tolerances, manufacturing routes and interchangeability. Register every direct dependency
by exact revision in `registry/dependencies.json`.

A candidate revision can coexist with an approved revision. Wagons adopt a new revision through an explicit
registry change, compatibility evidence and a fresh wagon regression. The selector treats the complete Git tree
of an approved revision as immutable. Do not consolidate visually similar prototype components without checking
the actual fit and role.

Historical SPA donor copies remain with their original deliveries. Source reuse in an old package does not
establish a qualified, independently adoptable component.

A wagon with dependencies must have its exact revision set recorded as `component_revisions` in its trusted
verification policy. The corresponding policy needs geometry and manufacturing checks for the actual adopted
interfaces. A historical import with no compatible policy cannot change revision or adopt a component.
