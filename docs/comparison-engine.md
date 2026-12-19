# Comparison engine

Hubgrard compares two local, stable repository directories without fetching
Git refs, contacting GitHub, running workflows or invoking the optional model.

```text
BASE ─ secure discovery + scanner + offline Day 2 analysis ─ snapshot ┐
                                                                  ├─ compare ─ trusted policy ─ risk / decision ─ text, JSON, HTML
HEAD ─ secure discovery + scanner + offline Day 2 analysis ─ snapshot ┘
```

Each side is discovered once. The scanner and evidence engine reuse those bounded
bytes. The existing YAML parser also extracts comparison context; there is no
second parser. Use immutable checkouts: filesystem reads cannot provide an atomic
snapshot of a concurrently changing repository.

## Identity and declarations

Jobs match only on `(relative workflow path, job ID)`. Display names are ignored.
Renaming a job or workflow produces removal/addition events. A job declaration
replaces the workflow block; removing it can expose inherited permissions rather
than remove access. Missing both blocks means unknown defaults. Explicit mappings
fill omitted configurable scopes with `none`. Shorthands follow the existing
scope-specific catalog, including read-only and write-only capabilities.

`none < read < write` applies only to known levels. A missing job is represented by
JSON `null`, distinct from `none`. Added/removed jobs have added/removed scope
rows; those rows are configuration additions/removals, not observed token grants.
`UNKNOWN_TO_EXPLICIT_WRITE` is a review signal, never a proven increase.
`PERMISSION_UNKNOWN` covers other transitions involving unknown access, including
unchanged unknown defaults. A separate `PERMISSION_SOURCE_CHANGED` row records
job/workflow/default precedence changes. Unchanged rows remain in JSON.

The summary counts added read/write grants with increases, and removed read/write
grants with reductions. It excludes unknown-to-write from increase counts.
Workflow/job additions and removals are also recorded separately.

## Snapshots and findings

Internal snapshot schema `1.0` is validated using a closed packaged JSON Schema
and semantic scope/identity validation. It includes workflow/job IDs, triggers,
selected permission blocks, normalized levels, locations, action references,
evidence IDs, scanner findings, recommendation confidence and completion status.
`source_status: no_workflows` stays visible. Empty repository snapshots are valid
comparison states so deleting the last workflow can be represented. `check` may
therefore pass with zero jobs; it is not evidence that workflows were inspected.
The original `scan`/`advise` no-workflow behavior remains unchanged (exit 2).

Finding IDs use SHA-256 over canonical rule, relative file, job, scope and category
fields. This is an identity function, **not authenticated evidence, context
fingerprinting or approval storage**. Source lines and explanation prose do not
participate. Findings become NEW, RESOLVED, UNCHANGED, MODIFIED (level/severity
changed) or UNVERIFIED. If either side is incomplete, all findings are conservatively
UNVERIFIED and permission/context/structure diffs are suppressed. No missing
result can be reported as a verified resolution.

Only matching scanner and catalog versions can be compared internally. There is
no import/export CLI for this internal Day 3 snapshot contract. Day 4 provides
`security_snapshot` envelopes through `snapshot` and `snapshot-info`, with context
binding and depth-40 validation. The original bounded decoder validates stored
snapshot data, but private context is deliberately not serialized; serialized
snapshots alone cannot reconstruct a full context comparison.

## Context and privacy

Trigger names, branch/path/schedule filters, runner configuration, deployment
environment and action references are compared structurally. Mapping order and
YAML comments do not matter; sequence order is retained conservatively. Different
representations or changed list ordering can produce a context review even when
runtime behavior might be equivalent. Changed fields and trigger names are
reported. Branch, runner and environment **values** are kept private and discarded
after comparison. Raw `run` commands, environment variables and credentials are
never included. Conditions and arbitrary expressions are not evaluated.

Context changes alongside selected sensitive writes cause default-policy review.
Trigger changes without matching sensitive access do not automatically block.
Third-party behavior, repository defaults and runtime access remain unknown.

## Bounds

All Day 1/2 limits remain in force. Serialized snapshot decoding is capped at
16 MiB and depth 32. Policy JSON is capped at 64 KiB/depth 16, 50 rules and 10,000
result rows. Review schema bounds include 40,000 permission/finding change rows.
Explicit report output is capped at 64 MiB combined UTF-8 content. These are local
resource protections, not GitHub limits. Oversized or unsupported analysis fails
closed with `INCOMPLETE`/exit 2.


## Optional context-bound approval monitoring

`--repo-id` and `--approvals` enable the separate versioned approval assessment.
Security contexts use typed canonicalization described in
[context-fingerprinting.md](context-fingerprinting.md); this does not silently
change the legacy private comparison representation above. Schema 4.0 combines
existing comparison data with approval state, drift and history. Incomplete context
in either target suppresses false resolved-finding/removal claims. Explicit policy
or `--require-approvals` enables enforcement; existing rules still apply.
