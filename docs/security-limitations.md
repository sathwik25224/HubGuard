# Security limitations

Hubgrard reports declared configuration and static evidence. It cannot establish
actual token usage, GitHub runtime grants, repository default permissions, fork
restrictions or cloud trust. `id-token: write` permits requesting an OIDC token;
external trust determines access. Unknown action behavior and scripts require
human investigation even when their declared context is fingerprinted completely.

Mutable action tags may change without a workflow edit. Repository scripts and
external reusable workflows are not fetched or hashed. Unchanged references do
not imply unchanged behavior. Expressions are never evaluated. Unknown schema
fields, declarations and unsupported structures cannot receive an approval.
Dependency graph hashing and display metadata inclusion can cause conservative
extra reviews. This is not a complete GitHub workflow syntax validator or a
software supply-chain security guarantee.

The scanner implementation, policy, clock, OS account and approval directory are
trusted. Reviewer labels and repository IDs are operator assertions. Unsigned
history can be rewritten by someone with store control; hashes are neither
signatures nor encryption. Restrictive permissions, no-follow paths, locking and
atomic publication address ordinary local hazards, not hostile root, mutable
mounts, compromised filesystems or all concurrent target mutations. Stable local
target trees are required. Store protections have been tested on Linux/POSIX;
Windows, macOS and network filesystems are unverified.

Approval writes are atomic per journal transaction. Report bundles use exclusive
individual files and can be partial after an I/O failure. Inspect any incomplete
operation before relying on its artifacts. A valid approval cannot suppress a
mandatory policy block. Explicit audit mode disables policy enforcement, not
input validation. Expiration depends on a trustworthy UTC clock.

The optional AI adapter is disabled by default and constrained to explanation
selection. Live Ollama generation remains unverified in this environment. Browser
visual inspection remains pending: the available Chrome sandbox failed and the
in-app browser rejected local-file URLs. No sandbox or URL restriction was
bypassed; automated HTML escaping, CSP and responsive-rule checks are separate
from visual acceptance. No dashboard screenshot is fabricated.

Dependency advisory and secret-pattern scans are point-in-time checks, not proof
of absence of vulnerabilities or credentials. Reviewer-entered reasons/labels
are intentionally stored; never paste credentials into them. No license has
been selected, so open-source release terms require the owner's decision.

## Optional local dependency evidence

[Dependency tracking](dependencies.md) can bind supported referenced local file
bytes to approvals. It remains a bounded static approximation: unsupported syntax
and failed requested reads are incomplete; external packages/actions and arbitrary
runtime dispatch are not resolved. Dependency comments can require fresh review.
