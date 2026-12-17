# Permission analysis and review-only remediation

Hubgrard infers operations from syntax; it never proves that an operation will run.
Jobs are analyzed independently. Job permission blocks replace workflow blocks;
omitted scopes become `none` only inside an explicit declaration. Missing both
blocks leaves defaults unknown. Trigger names do not establish runtime access.

## Catalog 1.0

The packaged JSON knowledge base was checked against official action documentation
on 2026-12-17. No catalog is fetched during a scan or advice run. Only these exact
version references are enabled; newer tags, full commit SHAs and unrecognized
references require review until explicitly verified and added.

| Action reference | Candidate | Supported input subset |
| --- | --- | --- |
| [actions/checkout@v4](https://github.com/actions/checkout/blob/v4/README.md#recommended-permissions) | `contents: read` | Default inputs only; empty `with` is allowed |
| [actions/setup-python@v5](https://github.com/actions/setup-python/blob/v5/README.md#recommended-permissions) | `contents: read` | Default or literal numeric/x `python-version` |
| [actions/setup-node@v4](https://github.com/actions/setup-node/blob/v4/README.md#recommended-permissions) | `contents: read` | Default or literal numeric/x `node-version` |
| [actions/upload-artifact@v4](https://github.com/actions/upload-artifact/blob/v4/README.md) | No configurable GITHUB_TOKEN scope inferred | Literal `path` required; optional literal `name` |
| [actions/download-artifact@v4](https://github.com/actions/download-artifact/blob/v4/README.md) | No configurable GITHUB_TOKEN scope inferred | Default current run/repository; optional literal `name`/`path` |

Setup actions' `contents: read` entries are conservative recommendations documented
by their maintainers, not a claim that installing a runtime itself always requires
that permission. Artifact upload uses the artifact service's runtime token, distinct
from configurable GITHUB_TOKEN scopes; see the official
[artifact toolkit configuration](https://github.com/actions/toolkit/blob/main/packages/artifact/src/internal/shared/config.ts).
Cross-run/repository artifact downloads have a documented `actions: read`
condition on the supplied token. Those inputs require manual review: Hubgrard
cannot identify the token's authority and never silently assigns it to GITHUB_TOKEN.

Each catalog entry records its version, operation, candidates, conditional
permissions, accepted inputs, conditions, confidence, limitations and source URL.
Version tags are mutable; this is a documentation snapshot, not integrity
verification of an action. Static literal inputs do not prove runtime validity.

## Confidence and statuses

- `high`: recognized operations, documented version references, satisfied supported
  input conditions, and no unresolved configuration. This still requires review.
- `medium`: some supported evidence, but conditions or inputs need verification.
- `low`: arbitrary shell steps, unknown actions, custom authentication, expressions
  or unsupported configuration prevent reliable inference.
- `unknown`: insufficient evidence, including unresolved reusable workflows with
  no locally analyzable steps.

Shell keywords can suggest testing, building, linting, publishing, releases,
deployment, issues or pull request management. Their presence never establishes a
permission requirement. Scripts are never parsed as executable programs or run.
Reusable references, deployment/conditional presence and token-reference booleans
are metadata; environment and credential values are not emitted.

Permission rows use `REQUIRED_BY_RULE`, `POTENTIALLY_EXCESSIVE`,
`INSUFFICIENT_EVIDENCE` or `NO_CHANGE_RECOMMENDED`; job recommendations can also be
`MANUAL_REVIEW`. A required candidate can be absent from the declaration; it is
reported for investigation, never automatically added. A missing observed operation
does not prove its permissions unnecessary. Missing/invalid declarations and
unknown operations prevent a complete removal recommendation.

Severity remains the Day 1 `warning`/`notice` finding classification and is separate
from confidence. A broad access warning may have low remediation confidence.
Recommendations include assumptions, source evidence, candidate changes, removed
levels, possible breakage, unresolved dependencies, validation steps and rollback.

## Patch previews

`hubgrard advise PATH --no-ai --patch-preview` requests a preview. It never writes
to PATH or applies a patch. Only a high-confidence, single-step default
`actions/checkout@v4` job with a known declaration at least as permissive as
`contents: read` is eligible. There must be an actual reduction. An explicit,
isolated job block is inserted when permissions are inherited, preserving the
workflow declaration and all sibling jobs.

Generation edits only permission lines in memory. Each candidate is reparsed
through the Day 1 safe parser. Validation requires identical semantic trees except
for that job's permission block, identical sibling declarations, exactly
`contents: read` in the proposed block and no increase to any configurable scope.
Unknown defaults cannot satisfy this monotonicity check. Action versions, triggers,
secrets, authentication and unrelated configuration must remain identical.

Flow-style jobs, inline/nonstandard permission layouts, comments inside a replaced
permission block, missing final newlines and other ambiguous layouts receive no
patch. Comments elsewhere and existing line endings are preserved. A refusal does
not hide the written recommendation. Any incomplete scan withholds all previews;
at most 20 previews are emitted per report.

Diffs intentionally have **zero context** so surrounding commands, environment
values and comments never enter the report. Both filenames are fixed placeholders;
use the accompanying `workflow` and `job_id` metadata to identify the source.
Previews are independent against the original snapshot. They are not a combined
patch or an automatically applicable artifact. Human reviewers should implement
the narrow permission edit, test in an isolated development branch with realistic
triggers and revert that edit through normal review if needed. No approval or
workflow execution is implied.
