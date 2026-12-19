# Local approval model

An approval binds `repository_id`, relative workflow path and job ID to explicit
permissions and versioned component/combined fingerprints. UUIDs identify records;
UTC creation/expiration timestamps define lifetime. A reviewer label, reason and
selected policy name/mode/digest provide local review context, not authentication.
The original record stays `active` in its creation event; replayed lifecycle state
separately records `active`, `revoked` or `replaced` without editing the original.

`approve` requires a validated snapshot, an explicit `--target`, a selected job,
reviewer, reason and positive expiry (`30d` or `24h`, at most 3650 days). It performs
a fresh scan, requires complete supported context and checks the selected digest
against the snapshot. Default behavior is a preview. `--confirm` is the explicit
write action. Existing approvals require `--replace ID`, a fresh snapshot and a
new confirmation; the new UUID links to the retained predecessor. Even expired
or revoked approvals require explicit replacement rather than silent renewal.

The directory defaults to `~/.local/share/hubgrard/approvals`, then respects
`HUBGRARD_APPROVAL_DIR` or explicit `--approvals`. It must be outside all targets.
The store is never discovered from HEAD. Owned directory mode 0700 and regular
single-link file mode 0600 are required; unsafe existing permissions are rejected,
not silently changed. POSIX directory locks serialize readers/writers. Each atomic
transaction is published to a new numbered JSON filename without overwrite.
Replacement and creation are one transaction. A crash may leave a staging file;
unexpected entries fail closed and require operator investigation. Do not delete
records to repair history blindly. Keep trusted backups outside targets.

## Assessment

| State | Meaning |
| --- | --- |
| VALID | Matching bound context, unexpired and unrevoked record |
| EXPIRED | Current UTC time is at or after expiration |
| REVOKED | Explicit revocation was recorded |
| CONTEXT_CHANGED | Non-permission context components differ |
| PERMISSION_CHANGED | Declaration, inheritance or resolved scope configuration differs |
| UNAPPROVED | Write-capable job has no applicable bound approval |
| REMOVED | Approved identity absent from a completely analyzed repository |
| INVALID_RECORD | Malformed, inconsistent or conflicting history; review is incomplete |
| INCOMPLETE | Reliable context/analysis cannot be established |

Multiple reasons are retained. Incomplete analysis precedes removal claims;
revocation, expiry, permission change and context change are displayed in that
order when coexisting. Clean read-only jobs without records remain in the main
analysis and do not count as unapproved sensitive jobs. Previously approved jobs
remain monitored even if their permissions are reduced.

Expiration uses an injectable Python clock for tests/demo; normal CLI operations
use the current UTC clock. Remaining seconds and a configurable warning window
(default seven days) are reported. Backdated/future or inconsistent history fails
validation. No CLI override can revive expired records by choosing a past clock.

## History and policy

The journal records `CREATED`, `REVOKED`, `REPLACED`, `EXPIRED_OBSERVED`,
`CONTEXT_CHANGE_OBSERVED`, `PERMISSION_CHANGE_OBSERVED` and `REVIEW_REQUESTED`.
Events include identity bindings, UUID, timestamp, reason and fingerprint. The
first three correspond to approval creation, revocation and replacement actions.
Comparisons/verification do not persist observations unless
`--record-observations` is supplied. Identical observation tuples
(approval ID, event category, current fingerprint) are deduplicated.

Approval rule types are documented in `policies/approval.json`. Monitoring alone
does not enable enforcement; use an explicit approval policy, `--require-approvals`
or `verify`. Valid approvals never override other blocking rules. Audit mode
retains concerns without policy enforcement; invalid analysis still fails.

Unsigned local records are not immutable, authenticated or tamper-proof. Someone
controlling the store can change both data and digests. OS permissions cannot
protect against the account owner, root, compromised scanner code or a malicious
filesystem. Repository identity is supplied by the operator, not verified online.
No migration from earlier days is needed: they had no persisted approval store.
Unsupported future schema/canonicalization versions are rejected; there is no
silent migration or automatic reapproval.
