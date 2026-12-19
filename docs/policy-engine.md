# Policy engine

Select a packaged policy name (`default`, `strict`, `development`) or an explicit,
independently trusted JSON path. The comparison command rejects policy paths
inside HEAD and refuses symlink components. It never discovers policy files in a
target. `check` permits a policy inside its single target only when explicitly
selected. The operator is responsible for trusting that file and the scanner.

```bash
hubgrard policy list
hubgrard policy validate policies/strict.json
hubgrard compare examples/base examples/head --policy policies/default.json
hubgrard compare examples/base examples/head --policy strict --mode audit
hubgrard check examples/secure --policy strict
```

## Configuration

Files use schema `1.0`, a name, a mode and up to 50 rules. Fields and values are
case-sensitive: JSON actions/severities are lowercase; report enums are uppercase.
Unknown fields/types/operators, duplicate keys/IDs, invalid scope/access pairs,
extraneous selectors, nonfinite numbers and excessive bytes/depth are rejected.
There is no expression language, executable plugin, `eval` or Python policy loader.
All schema references are packaged local definitions; user schemas are unsupported.

```json
{
  "schema_version": "1.0",
  "name": "Repository write review",
  "mode": "new_changes",
  "rules": [{
    "id": "ORG-CONTENTS",
    "name": "Review repository write access",
    "type": "sensitive_permission",
    "scope": "contents",
    "access": "write",
    "enabled": true,
    "severity": "high",
    "action": "review"
  }]
}
```

| Rule type | Match / selectors |
| --- | --- |
| `deny_write_all` | Selected declaration is `write-all` |
| `sensitive_permission` | `scope` exactly matches `access` |
| `restrict_scope` | Known level exceeds maximum `access` for `scope` |
| `missing_explicit` | Neither workflow nor job provides permissions |
| `unknown_permissions` | Unknown access, unresolved operations or an unknown transition |
| `sensitive_trigger` | Selected `trigger` coexists with write access |
| `new_job_sensitive` | A new job declares write access; full mode also covers existing jobs |
| `mutable_action` | Non-`actions/` reference without a 40-hex commit reference |
| `existing_findings` | Existing scanner finding identity remains; full mode covers all findings |

A commit-shaped action reference is a syntactic pin, not provenance verification.
The mutable-action rule excludes GitHub-owned `actions/` references by convention;
unknown actions still affect Day 2 confidence. Custom policies can intentionally
allow concerns, disable rules or contain no rules; use them only when independently
trusted. Mandatory parser/analysis failures cannot be disabled by policy.

## Modes and defaults

`new_changes` evaluates introduced permission levels, newly selected broad
blocks, newly unknown conditions and relevant execution-context changes. It does
not block unrelated edits solely for unchanged security debt. The packaged
default blocks new `write-all`, reviews new contents/packages/id-token writes,
reviews unknown transitions and selected sensitive trigger contexts, and warns
about existing findings. Existing unknown defaults can remain warnings in this
mode; use full review when establishing an initial baseline.

`full_repository` applies enabled rules to the complete HEAD snapshot. The strict
policy uses this mode, restricts contents/packages to read and id-token to none,
requires explicit permissions and reviews unresolved access, mutable third-party
references and sensitive jobs/contexts. A single-repository `check` defaults to
full evaluation unless audit is selected; an explicit `--mode` overrides it.

`audit` evaluates full HEAD, preserves policy matches and disables enforcement.
Complete audits exit 0 even with BLOCK/REVIEW matches. Incomplete audits exit 2.
The development policy uses audit with warning actions.

## Severity, confidence and decisions

Severity is review priority, not proof of exploitation. Policy severity can raise
the baseline priority: new selected sensitive writes are HIGH, other new writes
and unknown access are MEDIUM, ordinary reductions/unchanged rows INFORMATIONAL.
A matching default broad-write rule raises priority to CRITICAL. Job-wide policy
matches can annotate multiple scope rows; they do not create duplicate PG001/PG002
scanner findings. Policy rows and scanner findings are different counts.

Evidence confidence is inherited from Day 2 independently of severity. Context,
mutable third-party references and unknown evidence influence applicable policy
matches and manual review. No numerical score or AI decision is used. OIDC write
permits requesting a token; external trust governs cloud access.

Decision priority is `INCOMPLETE > BLOCKED > REVIEW_REQUIRED > PASS_WITH_WARNINGS >
PASS`. Matching actions are ALLOW, WARN, REVIEW and BLOCK. An ALLOW match does not
override another rule's block. Final decisions and exit codes are deterministic.

| Exit | Review decision |
| --- | --- |
| 0 | PASS / PASS_WITH_WARNINGS; completed audit |
| 1 | BLOCKED / REVIEW_REQUIRED |
| 2 | INCOMPLETE, invalid arguments or report I/O failure |

A PASS covers only this static review and the selected policy; it is not approval,
authenticated evidence or a complete security guarantee.

## Approval extensions

Day 4 adds eight optional types: `require_sensitive_job_approval`,
`require_reapproval_on_context_change`, `require_reapproval_on_permission_change`,
`reject_expired_approval`, `reject_revoked_approval`, `require_review_on_action_change`,
`require_review_on_environment_change` and `require_review_on_script_change`.
Existing mandatory fields (`id`, `name`, `type`, `enabled`, `severity`, `action`)
remain required. These rules have no scope/trigger selector. Unknown types still
fail validation. The packaged `approval` profile and `policies/approval.json`
combine approval review rules with a full-repository `deny_write_all` block.

Approval states are evaluated independently of ordinary BASE/HEAD deltas. Existing
rules are never removed or suppressed because an approval is valid. Enforcement
requires an explicitly selected approval policy, `--require-approvals`, or `verify`;
monitoring alone only adds assessment data. All enabled approval rules require an
explicit repository identity and validated external store. Incomplete context or
malformed history prevents a successful decision, including audit mode.
