# Architecture

## Imported observations

`observations.importer` validates bounded local native JSON and separately selected,
byte-bound trust assertions. `observations.matching` checks repository, commit,
context, job and static matrix identities. `observations.aggregate` reuses the
existing snapshot over one discovered byte set, retains the highest compatible
measured level and reports rejected evidence and coverage gaps. A separate bounded
matrix pass uses the same safe YAML parser; no expressions are evaluated.
`reporting.usage` reuses the protected output writer and offline HTML renderer.
Imported observations never enter the policy, approval or remediation pipeline.
Existing report formats and the dependency lockfile remain unchanged. See the
[observations guide](observations.md) for bounds and provenance limitations.

## Existing review pipeline

Hubgrard retains one discovery/parser/permission pipeline. `scan` reports explicit
permission declarations; `advise` adds offline evidence and optional constrained
local explanations. `comparison.snapshot` reuses a bounded discovery result and
normalizes the advice report. It additionally extracts security contexts only
when an explicit repository identity is requested. Context extraction uses the
same parsed syntax tree as the snapshot, without loading target Python modules.

The `context` package performs typed canonicalization, component hashing and
structural validation. `reporting.context_report` wraps the existing Day 3 snapshot
in a versioned security envelope. Raw scripts/inputs/environment values remain in
memory; exported contexts carry digests, booleans and bounded action references.

`approvals` validates records, applies UTC expiry, replays an append-only local
transaction journal and handles explicit creation/replacement/revocation.
`drift.detector` compares approved and current contexts. `policy.approval_rules`
extends the existing closed rule dispatcher; decision priority remains centralized
in `policy.decisions`. No model participates in approval or policy decisions.

`reporting.comparison_report` opts into approval monitoring when explicitly
requested. Existing review schema 3.0 remains unchanged without this option;
approval-aware reports use schema 4.0. The existing escaped dashboard renderer adds
approval, drift and history sections from structured report data.

## Resources and filesystem boundaries

- Discovery: 100 direct workflow files, 256 KiB each, no symlink components or
  nonregular files. YAML: 20,000 tokens and depth 40 before construction; aliases,
  merge keys, duplicate keys, tags and multiple documents are unsupported.
- Existing report budgets: 1,000 jobs, 20,000 permission rows, 100 steps/job,
  5,000 evidence items and 10,000 policy results. Existing patch/AI budgets remain.
- Imported security snapshots: 16 MiB, JSON lexical depth 40 and closed schemas.
- Approval journal: 1,000 transactions, 256 KiB each, 64 MiB total, 1,000 records
  and 10,000 events; depth 24, duplicate-key rejection and closed validation.
- Explicit report bundles: 64 MiB, outside all targets, no symlinks/overwrite.
- Store operations: directory descriptor locks, private owner/mode checks,
  inode-based target ancestry checks, exclusive staging, fsync, atomic exclusive
  link publication and directory fsync. No record is updated in place.

Every operation discovers each target once. Existing scanner/advice/snapshot
layers still parse the bounded bytes for their own validated representations;
Day 4 adds no additional parser pass inside snapshot context extraction. Approval
creation intentionally re-scans the target rather than trusting an imported file.
Schema checks are cached, but every imported record is validated. The bounded
journal is replayed in full; it is intended for a small local MVP store, not a
high-throughput central service. Performance evidence is in `docs/performance.md`.

## Optional local dependency evidence

`dependencies.provider` defines a read-only transport contract and descriptor-based
disk adapter. A scan-scoped tracker shares byte/work budgets, creates per-job graphs
and resolves only supported literals and bounded Python syntax. Manifests retain
paths, edge metadata and digests, never file bodies. Snapshots attach a separate
versioned component; approval comparison and policy precedence reuse the existing
pipeline. See [dependency tracking](dependencies.md).

Trade-off: a conservative, explicitly bounded grammar makes unsupported coverage
incomplete instead of attempting broad shell/Python interpretation that could
misidentify execution or weaken the existing read-only boundary.

## Potential exposure projection

`exposure.graph` builds a bounded typed graph from validated snapshots, with a
private step inventory collected during existing parsing and optional dependency
manifests. Serialized older snapshots use explicitly partial evidence. The same
versioned model drives JSON and `exposure.viewmodel`'s bounded HTML projection.
Shared job context is explicit; no edge asserts individual token use. See
[exposure](exposure.md) for limits and compatibility.

## Committed history

`history.reader` uses isolated trusted Git control metadata and bounded plumbing to
read local objects. `BlobProvider` supplies committed files through the existing
read-only contract. Snapshot construction accepts an explicitly supplied discovery
result; ordinary disk scanning retains its defaults. A run-local sanitized cache
and the existing comparison/policy functions drive `history.timeline`. Reports
never imply continuity through gaps. See [history](history.md) for boundaries.
