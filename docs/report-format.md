# Report format 1.0

The independent `usage` report also uses version `1.0`, distinguished by
`report_type: "usage"`. Its native input schemas, provenance handling, coverage
states, safe metadata and exit behavior are documented in
[imported observations](observations.md#report-and-exit-behavior). It does not
change the existing scan or review formats described below.

Scan reports retain the Day 1 JSON schema and PG001–PG003 rule IDs. Day 2 updates
the scanner version to 0.2.0 and adds a separate advice schema; the package rename
did not change saved report fields or require data migration.

`hubgrard scan PATH --format json` writes one JSON object and a trailing newline to
stdout. Keys are sorted, indentation is two spaces, and all non-ASCII/control
characters are escaped. Reports have no timestamp, target root, absolute path,
workflow name, command text, environment value or source excerpt. The same bytes
and filenames produce the same report with the same scanner/catalog version.

## Envelope

| Field | Meaning |
| --- | --- |
| `schema_version` | `"1.0"`; consumers should reject unknown major versions |
| `scanner_version` | `"0.2.0"`; catalog/rule changes may change comparisons |
| `scan_status` | `complete`, `incomplete`, or `no_workflows` |
| `runtime_access` | Always `unknown` in Day 1 |
| `files_discovered` | Number of matching direct entries, including refused entries |
| `files_attempted` | Matching entries attempted, at most 100 |
| `files_parsed` | Files with accepted YAML and basic workflow shape, even if permission values are unsupported |
| `files_skipped` | Entries beyond the 100-entry cap |
| `summary` | Counts of `jobs`, `findings`, `diagnostics` |
| `workflows` | Accepted workflow records, in filename order |
| `jobs` | Job records, ordered by file then job ID; includes clean jobs |
| `diagnostics` | Input/discovery issues; any issue makes the scan incomplete |
| `limitations` | Explicit limits on conclusions |

Counts may reflect partial enumeration if directory enumeration fails; the diagnostic
and `incomplete` status are authoritative. `files_attempted - files_parsed` includes
unreadable and rejected files. `files_skipped` counts the file-count cap overflow
only. A `report_limit` diagnostic means analysis stopped at 1,000 reported jobs or
20,000 stored explicit/normalized permission rows. Discovered/attempted files may
already have been read, and a workflow's `job_count` can exceed its number of emitted
jobs. Do not interpret missing jobs after this diagnostic as clean or deleted.
Oversized job/trigger identifiers (over 128 characters) or trigger lists (over 64
names) reject that file with `identifier_limit`. These are local safety limits.

`complete` means every selected workflow was reviewed within supported syntax; it
does not mean no findings or verified runtime safety. `no_workflows` has no workflow
records and exit 2. Input diagnostics and cap overflow have `incomplete` and exit 2.
Findings in a complete scan do not change exit 0. Exit 1 is reserved.

## Workflow and job records

A workflow records `file` relative to the target, sorted unique `triggers`,
`workflow_permissions` and `job_count`. Trigger filter values are not emitted.

A job records `file`, `job_id`, `triggers`, the job-key `source_location`, its original
`job_permissions` block, `permission_source` (`job`, `workflow`, `default`), normalized
`permissions`, `findings`, `assessment`, `runtime_access` and `limitations`.
`assessment` is `complete` or `incomplete` for the selected permission block only.
For example, a valid overriding job can be assessed while an unsupported workflow
block still makes the overall scan incomplete. Always inspect the envelope status.

A permission block has:

- `kind`: `absent`, `empty`, `read-all`, `write-all`, `mapping`, or `invalid`.
- `source_location`: position of the `permissions` key, or null if absent.
- `declarations`: only explicit scope entries, sorted by scope. Each contains
  `scope`, `declared_level`, `supported`, and its scope-key `source_location`.
- `valid`: false for invalid syntax, unsupported scopes or invalid scope levels.

Each normalized permission has `scope`, `declared_level`, `supported`, `derivation`
and `source_location`. `derivation` is `explicit`, `omitted`, `shorthand`,
`unknown_default` or `invalid`. Configurable scopes omitted from an explicit block
are `none`; their source points to that block. Shorthand rows also point to the
block. Missing both blocks emits one `scope: "*"`, `declared_level: "unknown"` row
with null source rather than fabricating per-scope defaults.

Levels are `read`, `write`, `none`, `unknown`, or null for arbitrary invalid input.
A known level invalid for a special scope, such as `id-token: read`, remains visible
with `supported: false`. Unknown valid scope identifiers remain visible; malformed
scope names become `[invalid-scope]`. There may be multiple redacted entries, so do
not use that placeholder as a unique identifier. Invalid blocks are not inherited
past and do not generate PG003 as though they were absent.

## Findings and diagnostics

Each finding is self-contained: `file`, `job_id`, `triggers`, `scope`,
`declared_level`, `source_location`, `permission_source`, `rule_id`, `severity`,
`category`, `reason`, and `limitations`. A PG001 finding uses scope `*` and level
`write-all`; PG002 uses its explicit scope and `write`; PG003 uses `*` and `unknown`.
Locations have one-based `line` and `column`. A missing declaration has null
location; the containing job's own location is still available in the job record.

Diagnostics contain `code`, a fixed `message`, nullable `file`, `job_id`, `scope`
and `source_location`. File-level YAML errors suppress jobs for that file. Scope
issues preserve the workflow/job record where possible. Diagnostic codes currently
include `invalid_target`, `unsafe_workflow_path`, `unsupported_platform`,
`discovery_error`, `nonregular_file`, `file_read_error`, `file_changed`,
`file_count_limit`, `file_size_limit`, `token_limit`, `depth_limit`,
`invalid_encoding`, `invalid_yaml`, `invalid_workflow`, `invalid_triggers`,
`invalid_jobs`, `invalid_job`, `duplicate_key`, `duplicate_anchor`,
`unsupported_alias`, `unsupported_tag`, `unsupported_merge`, `unsupported_key`,
`unsupported_directive`, `multiple_documents`, `invalid_permissions`,
`unsupported_scope`, `invalid_scope_level`, `identifier_limit`, and `report_limit`.

Diagnostics are ordered by file, job ID, line, scope and code. Findings are ordered
by scope within each job. Compare jobs by `(file, job_id)` and permissions by scope
under the same schema/scanner versions. Keep unsupported entries and overall status
in comparisons; an incomplete scan must never be interpreted as removing findings.

## Example from the broad fixture

The complete report is generated with:

```bash
hubgrard scan tests/fixtures/broad --format json > outputs/day1-demo.json
```

Selected actual finding fields (not a standalone full report):

```json
{
  "file": ".github/workflows/ci.yml",
  "job_id": "release",
  "permission_source": "workflow",
  "rule_id": "PG001",
  "scope": "*",
  "declared_level": "write-all",
  "severity": "warning",
  "source_location": {"column": 1, "line": 3}
}
```

The `build` job is also present with `findings: []`, `contents: read` sourced from
line 8 and omitted scopes `none` sourced from line 7. Top-level summary is
`{"diagnostics": 0, "findings": 1, "jobs": 2}` and runtime access remains `unknown`.

JSON escaping is an output transport protection, not a trust upgrade. Consumers
must escape decoded strings again for their presentation context.


## Day 2 advice schema 2.0

`hubgrard advise PATH --format json --no-ai` produces a separate envelope with
`report_type: "advice"`, `schema_version: "2.0"`, `scanner_version: "0.2.0"`,
`catalog_version: "1.0"`, `analysis_status`, `runtime_access`, `jobs`, `workflows`,
`diagnostics`, `limitations`, `summary` and AI configuration/availability flags.
`analysis_status` is `complete`, `incomplete` or `no_workflows`; exit semantics match
scan. Unknown operations yield explicit manual-review records, not a claim that
workflow behavior is fully understood. Resource limits make analysis incomplete.

Each job contains `workflow` (relative path), `job_id`, `triggers`, source location,
`declared_permissions` (source, job block and normalized rows),
`candidate_permissions`, evidence, context, unchanged Day 1 findings,
`recommendation_confidence`, severity, recommendation, impact analysis,
`manual_review_required`, patch availability/status, optional preview, AI fields,
explanations and limitations. The selected workflow block remains available in the
`workflows` array. Evidence has action/version metadata, step kind, inferred
operation, line/column, condition status, issues, candidate scopes and conditional
requirements on separately supplied credentials; values of
commands, environments, comments and expression text are excluded.

Candidate maps are evidence-supported partial candidates, **not complete proposed
permission blocks unless confidence and recommendation conditions support that
interpretation**. Unknown candidate levels are JSON null in permission-analysis
rows. For bounded high-confidence jobs, omitted candidates are `none`; this is still
a review proposal, not proof that unobserved permissions are unnecessary.

`recommendation.status` uses `REQUIRED_BY_RULE`, `POTENTIALLY_EXCESSIVE`,
`INSUFFICIENT_EVIDENCE`, `MANUAL_REVIEW` or `NO_CHANGE_RECOMMENDED`.
`recommendation.patch_eligible` expresses the semantic eligibility gate;
`patch_available` is true only after requested generation and validation succeed.
Missing previews have an explicit status. All changes require human review even
when `manual_review_required` is false (that flag identifies unresolved evidence).

`explanation_source` is `deterministic` or `local_ai_advisory`. Deterministic
explanations are always retained separately. AI selection can vary, so comparisons
must exclude advisory fields from security decisions. Offline JSON has stable
sorted keys and no timestamps. Diagnostics and incomplete statuses must be retained
by comparison consumers. There are no stored approvals or automatic migration of
prior reports; schema 1.0 scans remain separate from schema 2.0 advice.

## Day 3 review schema 3.0

`compare` and `check` emit a separate schema, preserving the Day 1/2 contracts.
The root includes `report_type: review`, tool/scanner version, analysis status,
final decision/reasons, runtime access (`unknown`), comparison kind, selected
policy/evaluation statistics, summary, BASE/HEAD snapshots, structure changes,
permission changes, differential findings, context changes, policy results,
recommendations, limitations and diagnostics. All fields are structured and the
packaged `review_schema.json` rejects unknown fields.

Snapshot schema `1.0` is distinguished from scan schema `1.0` by `report_type`.
It contains the normalized declarations and offline evidence described in
[comparison-engine.md](comparison-engine.md). Private context values are not
serialized. No timestamps or absolute target/output paths appear in JSON.

`permission_changes` includes unchanged rows. A null access level means an absent
job; `unknown` means access cannot be established. Source-change rows use `*` and
job/workflow/default source labels. Unknown-to-write is its own classification.
`finding_changes` carries stable ID, status and nullable before/after records.
Line/prose changes do not change finding identity. `policy_results` are distinct
from scanner findings and carry severity, action, status and reason.

Incomplete analysis suppresses policy evaluation and verified structural/access
changes; findings remain UNVERIFIED. `rules_evaluated` is then zero, not a claim
that rules passed. The INCOMPLETE decision outranks all findings. Report I/O
failures use exit 2 and fixed stderr messages; a complete report written elsewhere
does not make an unsuccessful output operation successful.

## Day 4 security snapshots and approval-aware reviews

The security snapshot envelope is schema `1.0`, report type `security_snapshot`,
with explicit repository identity, UTC creation time, completeness, the existing
normalized analysis snapshot, and safe per-job contexts. It differs from Day 3's
internal snapshot type. Packaged `security_snapshot_schema.json` and
`context_schema.json` are closed contracts, with additional cross-binding checks.
Imported snapshots are bounded to 16 MiB/depth 40 and never trusted as approvals.

Ordinary comparison/check reports remain schema `3.0`. Explicit approval monitoring
produces schema `4.0`, adding `approval_review`: evaluation time, repository ID,
state counts, per-job reasons/expiry/remaining seconds, safe drift metadata and
bound journal history. Invalid approval data makes the overall decision incomplete.
The approval record and journal have independent version `1.0` schemas. There is
no silent schema migration. Source lines are evidence, not fingerprint input.

Raw scripts, environment values, sensitive action inputs and confidential
expressions are not included. Action metadata is bounded and classified; unknown
references expose digests only. Explicit reviewer reasons are retained as supplied
printable text and must not contain credentials. Reports are unsigned untrusted
artifacts, not attestations of identity or runtime access.

## Opt-in dependency evidence

Tracked reviews use `3.1` (or `4.1` with approval monitoring), adding
`dependency_review` with independent BASE/HEAD manifests and file changes.
Manifests are `1.0`; tracked contexts are `1.1` with `dependency_manifest` and a
`file_dependencies` component. Existing untracked formats remain unchanged.
Changed files include an explanatory path, alternative shortest-path count and
affected write scopes. Approval changes include `DEPENDENCY_CHANGED` and
`dependency_changes`; missing previous coverage has a null previous digest.
See [dependencies.md](dependencies.md) for limits and compatibility.

## Exposure formats (feature 02)

New review output uses `3.2` / approval-aware `4.2`, adding the required `exposure`
component. Standalone `hubgrard exposure` emits that identical component as schema
`1.0`. Older review formats remain valid. Nodes, edges, jobs, declarations,
capabilities, uncertainties, summary totals and comparison changes are structured;
runtime evidence is explicitly absent. Policy outcomes and persisted snapshots
are unchanged. See [exposure format and limits](exposure.md).

## History format (feature 03)

Standalone history uses schema `1.0`, report type `history`; existing report and
snapshot versions are unchanged. Commit rows retain first-parent traversal order,
full IDs, UTC timestamps, permission/dependency events, current policy outcomes
and gaps. Open-grant summaries separate first observation from current-level
evidence and report unknown coverage. The same model feeds JSON and bounded HTML.
See [history format and limits](history.md).
