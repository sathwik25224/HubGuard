# Security context fingerprints

Canonicalization version 1.0 consumes bounded YAML syntax nodes without custom
constructors. Maps become sorted key/value arrays; sequences retain order.
Scalars carry explicit string, integer, boolean, null or float tags. Integers
normalize supported numeric bases; finite decimals normalize coefficient/exponent
without floating-point rounding. Unsupported timestamps, nonfinite numbers and
ambiguous structures require review. Missing values have their own representation;
missing permissions and an explicit empty mapping never become equivalent.

Comments, key ordering, indentation outside scalars and source lines do not affect
the combined digest. Equivalent supported scalar syntax is normalized. Trigger
shorthands `on: push`, `on: [push]` and `on: {push: null}` normalize to the same
mapping. Meaningful scalar whitespace, scripts, expressions, sequence order and
scalar types are preserved. Display-name changes are conservatively included.
This is a documented subset of equivalence, not a full GitHub expression evaluator.

Domain-separated SHA-256 uses Python `hashlib` over deterministic UTF-8 JSON.
Every digest includes a Hubgrard domain, canonicalization version and component
identity. Components cover permissions/inheritance, triggers/filters, ordered
actions, scripts/shell/working directory, inputs, runner, deployment/environment,
conditions, defaults, authentication, reusable workflows, dependencies, complete
steps and remaining job/workflow settings (containers, services, matrix, outputs,
concurrency, timeout and failure behavior). Unknown top-level/job/step fields and
unsupported structures make context incomplete. Explicit known action behavior
is not required for a complete *static configuration* fingerprint; it remains
uncertain in the separate evidence analysis.

When `needs` is present, the dependency component includes the entire workflow job
graph conservatively. This covers transitive declared dependencies but can
invalidate approval after an unrelated sibling change. External reusable contents
and repository script files are not resolved by default. Opt-in
[dependency tracking](dependencies.md) adds bounded local file evidence as a
separate versioned component. The source declaration and selected
scope mapping both participate in permission binding.

Exported context contains component digests, repository/workflow/job identity,
permissions, bounded safe action identifiers/references, source location and
coarse authentication booleans. The combined fingerprint includes all those
security fields except source location and the fingerprint itself. No raw scripts,
environment values, action inputs or confidential expressions are exported.
Unknown/nonstandard action references expose only a digest. Authentication flags
indicate declared references/configuration, never actual secret values or authority.

Digest formats, supported versions, scope levels, ordered metadata, identity
bindings and recomputed combined fingerprints are validated. Imported digests
cannot prove authenticity; approval additionally requires a matching fresh scan.
Digests are not encryption: low-entropy values may be guessable. Protect snapshot
and approval metadata appropriately.
