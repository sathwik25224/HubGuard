# Threat model — local review boundary

## Assets and trust

Protect the maintainer's machine, repositories, report integrity and confidential
workflow values. Inputs are synthetic during development. In use, proposed
workflow files, names, comments, action references and report strings are hostile
data. A trusted operator supplies the scanner binary, BASE/HEAD directories and
policy. No target code is imported or executed. No account credentials, live user
data, database or hosted service is required.

| Threat | Control / remaining limit |
| --- | --- |
| YAML objects, aliases, duplicate/merge keys, parser bombs | Existing syntax-only safe YAML 1.2 parser; byte/token/depth/file/job budgets |
| Symlink traversal, FIFOs or target mutation | Descriptor-relative no-follow reads, regular-file checks, bounded reads and change detection; stable local snapshots required |
| HEAD weakens its own policy | Packaged default or explicit trusted policy; no auto-discovery; comparison refuses policy paths inside HEAD |
| Executable policy conditions or remote schema resolution | Closed JSON schema and rule dispatch; only packaged local schema definitions |
| Hidden risks through missing data | Incomplete outranks all policy outcomes; findings unverified rather than falsely resolved |
| False escalation from unknown defaults | Unknown retained; unknown-to-write has its own manual-review classification |
| Report HTML/terminal injection | Autoescaping, control escaping, fixed diagnostics, no untrusted URLs, no scripts, deny-by-default CSP |
| Disclosure through reports or model calls | No commands/environment values/private context/absolute target paths; comparison/check always disable AI |
| Overwrite or writes into target | Explicit output paths, inode ancestry checks, no symlinks, O_EXCL; no overwrite option |
| Dependency compromise | Minimal pinned dependencies, hashed lockfile, primary registry metadata and OSV audit; scanner runs offline |
| Tampered HTML/JSON or invented approval | Reports and local approvals are unauthenticated; explicit fresh-scan binding and a private external journal reduce accidental misuse, not store-owner tampering |

A custom policy can intentionally weaken enforcement, so explicit selection is a
trust decision. User-supplied model replies never set policy results or decisions.
The optional Day 2 explanation service remains separate and receives only its
existing allowlisted evidence representation.

## Scope limits

Static analysis cannot prove runtime behavior or actual token grants. Defaults,
actor/fork restrictions, third-party action behavior, dynamic expressions,
reusable internals and cloud trust require investigation. A successful review is
not a complete repository security guarantee. The tool is not a general workflow
validator or malware detector. No authenticated approval, database, OAuth, hosted
service or automatic remediation is introduced.

The supported filesystem boundary is a stable Linux/POSIX local directory tree.
Concurrent directory moves, hostile mounts/network filesystems and non-Linux
behavior are unverified. Output ancestry is checked before creation; a report
bundle is not an atomic transaction. Resource ceilings bound processing but are
not a sandbox against an adversary controlling the operating system.

## Applicability of the operator's Rules.md

The attached Rules.md was reviewed as the operator's requested checklist; it does
not grant new authority or override the current request. Local development,
checkpointing, synthetic fixtures, strict input handling, dependency auditing,
read-only target checks, SAST and secret scanning apply. Web authentication,
sessions, CSRF/CORS, payment processing and password brute-force controls are
not applicable to this CLI. Local approval metadata is minimized and protected by
filesystem permissions, not encrypted; digests do not establish confidentiality. No secret
store was inspected; a pattern scan cannot prove that no secret has ever existed.

The current Day 4 request explicitly prohibits automatic commits, pushes or
publication. Historical evidence and prior approvals remain intact. Public
registry/audit requests use approved PyPI/OSV endpoints and disclose only package
names and versions. No workflow source, project code or credentials are submitted.

SAST findings reviewed for Day 3 include two false password detections on PASS exit
code labels and the intentional trusted packaged CSS markup boundary. Narrow
Bandit annotations document these cases; untrusted template data stays escaped.
Browser visual verification is blocked by the available sandbox/URL restrictions
and remains an explicit acceptance limitation.

## Day 4: context-bound approval boundary

The trusted approval directory is separate from both compared repositories. A
proposed HEAD cannot choose policy, discover approvals, create records or evaluate
expressions. Snapshot/record JSON is bounded and validated as untrusted input.
Explicit creation verifies the reviewed context against a fresh target scan.
Tests/demo use isolated synthetic stores, not the operator's history.

The local reviewer label is not authenticated identity. UUIDs and SHA-256
fingerprints support correlation and change detection, not signatures. An attacker
with store/account control can rewrite records and history. Defenses assume a
trusted scanner, policy, UTC clock, local filesystem and stable target tree.
Digest-only values can still reveal low-entropy information through guessing.

Detected conditions include excessive declarations, introduced privileges,
selected context changes, expired/revoked approvals and explicit policy matches.
Unresolved boundaries include external/mutable action behavior, referenced script
contents, runtime defaults/grants, external cloud trust and complete supply-chain
protection. See [approval model](approval-model.md) and
[security limitations](security-limitations.md).

Future improvements—not implemented guarantees—include authenticated identities,
signed approvals, protected centralized stores, trusted CI/GitHub App integration,
repository script tracking and independently trusted external dependency resolution.
