# Security policy

Hubgrard is a local static analysis release candidate, currently `1.0.0rc1`.
No production support window or long-term supported release has been established.
Use the latest reviewed source and read the [security limitations](docs/security-limitations.md).

## Reporting a vulnerability

Do not post credentials, private workflows or exploit-sensitive details in a
public issue. Use the repository's private vulnerability reporting channel if
the owner has enabled it. Otherwise ask the maintainer through the repository for
a private reporting channel before sharing sensitive material. No dedicated
security contact address or response-time commitment has been established here.

Include the affected version, OS/Python version, impact, expected/observed behavior
and a minimal synthetic reproducer. Redact private paths, tokens, reviewer data
and repository contents. Do not test against repositories/accounts you do not own
or have explicit authorization to assess.

## Trusted execution assumptions

The scanner, chosen policy, UTC clock, account and external approval directory
must be trusted. Run against stable local target trees. Never run the scanner
from untrusted target code or install dependencies from that target. The CLI does
not execute workflows, fetch actions or resolve credentials. AI explanations are
optional and cannot grant approvals or override policy.

Local approvals are unsigned; reviewer names are labels, not authenticated people.
Filesystem protections do not withstand root, compromised accounts or malicious
filesystems. Runtime access, external dependency behavior, unchanged script-file
contents and cloud trust are outside static guarantees. See the
[threat model](docs/threat-model.md) and [approval model](docs/approval-model.md).
