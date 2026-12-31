# Imported permission observations

`hubgrard usage` compares explicit declarations with **local, supplied evidence**.
It never instruments a workflow, intercepts a token, fetches GitHub data or executes
target code. Observations are advisory: they cannot lower permissions, approve a
job, suppress findings or change an existing scan/check/compare/verify decision.
A completed usage report is not a policy pass or permission-removal recommendation.

## Setup and reproducible synthetic demo

Use Python 3.12 in this trusted checkout:

```bash
uv sync --locked --group build --python 3.12
.venv/bin/hubgrard usage --help
.venv/bin/hubgrard usage examples/observations/repository \
  --repo-id demo/project \
  --commit aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa \
  --import examples/observations/native.json \
  --trust examples/observations/trust.json \
  --as-of 2026-12-31T12:00:00Z --format json
```

The committed fixture contains two synthetic test runs reporting `contents: read`,
one release run reporting `contents: write` and `packages: write`, and a fourth
run where the job was skipped. Actual output has **4 accepted records, 4 distinct
runs, 4 attempts, 1 skipped job, observed contents write and packages write**.
Provenance is `simulated`; these files are not evidence of live GitHub activity.
All four fixture records bind the current synthetic job's context fingerprint.

Replace `native.json` with `without-release.json` in that command. The report
retains **contents read**, shows **packages no_data** and lists **release** as a
missing trigger scenario. The skipped release run does not cover that scenario.
Both demos exit 0 because import/analysis completed; the coverage warnings remain.
The example trust file pins both fixtures as simulated, never verified.

Omit `--format` for the CLI table. Use `--format html --output /separate/usage.html`
for the standalone offline dashboard, or `--format json --output /separate/usage.json`.
Outputs must be outside the scanned repository, with no symlink components and
no existing destination. Without `--output`, output goes to stdout. The optional
HTML view has escaped values, packaged CSS, restrictive CSP and no scripts/network.
Do not overwrite the supplied fixtures or their trust assertions for real evidence.

## Native interchange version 1.0

The packaged [JSON Schema](../src/hubgrard/data/observations-v1.json) is the structural
contract. Scope-specific and coverage semantics are also validated in Python.
The envelope contains exactly `schema_version: "1.0"` and a `records` array.
Every record requires these fields:

| Field | Contract |
| --- | --- |
| `source` | Exactly `{"type":"native","version":"1.0"}`; no vendor compatibility implied |
| `provenance_status` | `unverified`, `verified` or `simulated`; producer claim only, never grants trust |
| `repository_id`, `commit_id` | Owner/name and full lowercase 40- or 64-digit hexadecimal commit ID |
| `workflow`, `job_id` | Direct `.github/workflows/*.yml` or `.yaml` path and job identifier |
| `context_fingerprint` | Existing Hubgrard context SHA-256 fingerprint, or null when unavailable |
| `run_id`, `attempt` | Positive decimal run ID string, positive integer attempt (1–1000) |
| `matrix` | Exact typed variant mapping; `{}` for a job without a matrix |
| `trigger` | Matching workflow trigger name; branch/ref/event payloads are not imported |
| `completed_at` | Valid UTC time in `YYYY-MM-DDTHH:MM:SSZ` format |
| `outcome` | `success`, `failure`, `cancelled`, `skipped`, `timed_out`, `neutral` |
| `coverage` | `complete`, `partial`, `none`, `skipped` |
| `evidence_kind` | `measured_operation` or `reported_recommendation` |
| `scopes` | Supported permission names mapped to `none`, `read`, `write`, respecting scope-specific levels |

`measured_operation` means the producer asserts an operation measurement; the
importer does not independently verify it. `reported_recommendation` preserves a
recommendation separately and can never establish measured coverage or observed
use. Recommendations cannot use `coverage: complete`. `skipped` outcome requires
`skipped` coverage and empty scopes. `none` coverage also requires empty scopes.

An omitted scope means unknown, never none. Explicit `none` means **no use observed**
only for a successful, completely measured job; it is not proof of unnecessary
access. Positive reads/writes from partial or failed runs remain relevant and
carry coverage warnings. `id-token: read`, unknown scopes and invalid levels are
rejected. `id-token: write` does not establish cloud access.

Only bounded ASCII identifiers are supported. Workflow basenames have at most
120 characters before the extension; job IDs at most 100 and trigger names 64.
Matrix keys/strings allow letters, digits, `_`, `.`, `+`, `-` (1–80 characters),
with at most 16 axes and signed 32-bit integers or booleans as other values.
No labels, headers, URLs, scripts, environments, inputs, arbitrary metadata or
raw HTTP logs are accepted. Never supply secrets. Unknown fields reject a record;
error messages and quarantine entries do not echo rejected values. A sensitive
value deliberately disguised as an allowed identifier cannot be classified as a
secret by this format; producers must export only approved metadata. Matrix labels
are used transiently for exact matching, then represented by opaque digest IDs.

## External trust and matching

Supply `--trust FILE` explicitly, outside the target. No target policy, environment
variable or automatically discovered file is accepted as observation trust. The
[trust schema](../src/hubgrard/data/observation-trust-v1.json) accepts:

```json
{
  "schema_version": "1.0",
  "imports": [
    {"sha256": "<64 lowercase hex digits for the exact import bytes>", "status": "verified"}
  ]
}
```

Replace the explanatory digest placeholder before use. After independently
checking an export's origin, attribution and completeness, an operator may record
its SHA-256 digest and `verified` status in a separate trusted file. `simulated`
is exclusively for synthetic examples. A digest binds bytes; it does not prove
runtime behavior. The status means operator-verified provenance, not Hubgrard
vendor authentication. The importer has no signing or vendor verification service.
Protect the trust configuration from the target's author. Symlinks and hard-linked
trust files are refused. Editing any import byte invalidates its trust entry.

Without an external matching digest, records are quarantined as
`unverified_provenance`, regardless of their self-asserted status. Matching compares
repository, selected commit, workflow, job, matrix identity and trigger. A supplied
fingerprint must equal the current scanner's context fingerprint; a missing one
adds `context_unbound`. Fingerprints are comparisons, not authentication. The CLI
accepts a caller-selected repository/commit identity and **does not prove that
PATH contains that commit**. Use an independently verified, stable checkout and
provide the fingerprint wherever possible.

Static matrices support Cartesian axes, `exclude`, `include`, and include-only
forms. Expressions, dynamic/object-valued matrices, empty/oversized matrices and
unsupported strategy structures are unresolved and make analysis incomplete.
Expressions are never evaluated. Missing trigger × matrix scenarios are listed
explicitly; seeing each trigger and each variant separately is not full coverage.

Records older than `--max-age-days` (default 30, allowed 1–3650) or later than the
reference time are quarantined. Default `--as-of` is current UTC; pin it for a
reproducible report. Age is measured against that reference, not authenticated
wall time. The example uses a fixed historical reference for reproducibility.

Deduplication uses repository/commit/workflow/job/matrix/run/attempt identity.
Exact duplicate records count once even across files. Different attempts remain
separate and all compatible positive evidence contributes its highest level.
Conflicting duplicates are all quarantined, produce `inconsistent_evidence` and
exit 2; neither the first nor latest record silently wins. Contradictory triggers
for the same workflow run are also quarantined. A simulated duplicate never
becomes verified through deduplication. Mixed provenance is shown explicitly.

## Report and exit behavior

Usage JSON is separately versioned as `schema_version: "1.0", report_type: "usage"`.
It includes reference time, selected identity, source scan status, counts, safe
rejection indices/reasons, and stable workflow/job rows. Rows carry context
fingerprints, opaque matrix identities, run/attempt metadata, age, provenance,
coverage warnings and per-scope manual verification guidance. JSON keys and job
ordering are stable for identical inputs and `--as-of`. Import/record indices
refer to the supplied argument and array order; changing that order changes them.
Existing scan, snapshot, approval and review schemas are unchanged.

Per-scope states are `no_data`, `no_use_observed`, `observed_read`, `observed_write`
and `inconsistent_evidence`. A measured level above a known declaration keeps the
level visible, marks inconsistency and requests investigation of attribution,
other credentials or stale inputs. It never asserts compromise. No policy action
is inferred. Recommendations remain in `reported_recommendation` only.

Coverage requires a successful complete **measurement** for each expected
trigger/matrix pair, and explicit scope coverage for each scope. Skipped or partial
runs, uncovered scopes and missing scenarios request follow-up tests, including
conditional publishing/release steps where applicable. Even a complete matrix of
reported scenarios does not establish all branch, actor or credential coverage.

| Exit | Meaning |
| --- | --- |
| 0 | Completed usage analysis, including advisory gaps or attribution warnings; no enforcement decision |
| 1 | Reserved for existing enforced review/block commands; usage does not enforce policy |
| 2 | Incomplete/invalid scan, no workflows, invalid input, rejected/quarantined evidence, conflicting duplicates, unresolved matrices or unsafe output |

Absent imports yield `no_data` for every job, with incomplete evidence coverage,
while a valid scan can still exit 0. Malformed envelopes, duplicate JSON keys or
unreadable files abort safely; no partial report is claimed. Individually malformed
records are counted under `rejected`; well-formed but unmatched/untrusted records
under `quarantined`. Both make the report incomplete. Deduplicated records are
counted separately; they do not increase distinct-run counts.

## Resource and safety limits

- At most 8 local import files, 256 KiB each; 1,000 combined records, 8 KiB per
  normalized record, JSON depth 12. Duplicate keys and nonfinite numbers fail.
- Trust configuration: 256 KiB, depth 12, 64 unique digest assertions.
- Existing scanner limits remain: 100 direct workflow files, 256 KiB per file,
  20,000 YAML tokens, depth 40, plus existing job/report budgets.
- Usage: 1,000 jobs, 256 static variants per job, 256 values per axis/include/exclude
  list, 4,096 combined trigger/matrix scenarios, 64 MiB rendered output.
- Descriptor-relative no-follow reads reject symlink components and nonregular
  imports, including FIFOs. Explicit outputs reuse the protected report writer.
- No network, target imports, dependencies, subprocesses, token interception,
  model requests, persistent observation cache or target writes are introduced.

## Monitor/Advisor mapping guide; no adapter shipped

Reviewed on 2026-12-31:
[Monitor documentation](https://github.com/GitHubSecurityLab/actions-permissions/blob/main/monitor/README.md)
and [Advisor documentation](https://github.com/GitHubSecurityLab/actions-permissions/blob/main/advisor/README.md).
Monitor documents per-job recommendations and artifacts consumed by Advisor;
Advisor combines runs. Those pages do not establish the full versioned interchange
and attribution contract required here. No genuine supported export fixture was
verified, so this feature **does not implement or claim vendor compatibility**.
There is no adapter version to pin. Do not install or run either tool through this
importer, and never supply its raw HTTP traffic or authorization headers.

A future, separately reviewed converter must pin a genuine export version and
fixture, preserve the native strict schema, and independently bind missing
repository, commit, job, matrix, run/attempt, time and context metadata. It must
reject missing identity rather than invent it. Summary recommendations map only
to `reported_recommendation`, with partial/none coverage; they are not direct API
activity. Preserve upstream coverage limitations, including unsupported API paths,
runners and third-party token use. Only separately documented measured operations
may map to `measured_operation`. Conversion alone cannot establish trust.

Decisive trade-off: a closed native format with operator-controlled, byte-bound
provenance provides usable local evidence now without inventing vendor attribution
or weakening the existing decision pipeline.

## Verification and rollback

```bash
.venv/bin/python -m pytest -q tests/test_observations.py
.venv/bin/python -m pytest -q
```

Regression tests cover identity/trust/age mismatch, attempts, matrices, duplicates,
malformed records, hostile labels, secret sentinels, absent data, failed/skipped
runs, safe outputs, unchanged targets, socket rejection and unchanged scan/policy
results. See [progress](progress.md) for actual counts and clean-install evidence.

No persistent configuration migration, approval change or lockfile change is
needed. To stop using this feature, stop invoking `usage`; existing commands retain
their behavior. Remove only separately generated reports/trust files you own if
no longer needed. A code rollback can remove the new package, schemas, renderer,
template, example and tests plus the usage CLI/schema registrations; preserve
unrelated changes. No commit/push or deployment is part of this milestone.
