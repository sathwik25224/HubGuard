# Security model

Hubgrard runs in a trusted development environment against untrusted workflow
files. Repository maintainers, pull request contributors and malicious action
metadata may influence the input. Local model replies are also untrusted.

## Threats and controls

| Threat | Control |
| --- | --- |
| YAML object execution or expansion | Syntax-tree composition only; no constructors, aliases, merges, explicit tags or multiple documents |
| Resource exhaustion | Day 1 byte/file/token/depth/job/permission budgets; advice caps 100 steps per job and 5,000 evidence items overall |
| Filesystem escape or replacement | Descriptor-relative POSIX reads; no-follow directories/files; reject symlinks/nonregular files; file-change checks |
| Workflow execution | No subprocesses, target imports, expression evaluation, action fetches or script execution in analysis |
| Overconfident permission removal | Documented catalog, explicit uncertainty, unknown defaults and manual review; no changes inferred from trigger alone |
| Unsafe patch | Checkout-only gate, safe reparse, semantic comparison and monotonic per-scope validation; never apply |
| Prompt injection or private-code disclosure | Construct allowlisted enum/boolean evidence; exclude arbitrary target strings and values from prompts |
| Malicious model output | Constrained explanation IDs; reject arbitrary text, schema extensions, tools and malformed output |
| Network redirection or proxies | Literal loopback endpoint only; no redirect handling, environment proxy inheritance or configurable host |
| Slow or excessive model output | Connection/socket shutdown deadline, response body cap, request cap and four-job request budget |
| Terminal injection or leaked exceptions | ASCII escaping of untrusted report metadata; fixed diagnostics; no source/error excerpts |

Original scanner budgets remain 100 files, 256 KiB/file, 20,000 YAML tokens/file,
depth 40, 1,000 jobs and 20,000 permission rows. Advice retains those limits and
shares the same discovery byte snapshot with scan analysis. One context tree is
retained at a time. Limit failures are explicit `incomplete` reports and exit 2;
unsupported operations instead remain visible as manual-review evidence. Empty
workflow sets are `no_workflows`, exit 2, not successful clean analyses.

Day 2 added no runtime dependencies. YAML parsing remains on the existing locked
ruamel.yaml version. Network integration uses Python's standard library. The action
catalog ships in the wheel; scans do not depend on network availability.

## Confidentiality and trust boundaries

No actual credentials are inspected. Presence of token references is recorded as a
boolean; environment values and expression text are discarded. Model requests
never include arbitrary job names, IDs, filenames, repository names, comments,
commands, action identifiers or secrets. Reports do include local review metadata
such as job IDs, relative filenames and bounded action references; protect saved
reports and escape decoded data for every downstream display context.

The trusted loopback service remains operator-controlled; Hubgrard cannot prove
that it has no external forwarding or compromised model. Configure Ollama's
local-only mode. Strict model output allowlisting prevents arbitrary model text
from entering reports and does not attempt to detect every possible instruction
using keyword filters.

The process cannot provide an atomic repository snapshot across concurrently edited
files. Directory enumeration time and hostile/network filesystem behavior are not
fully controlled. Linux is tested; non-POSIX platforms fail closed. This is neither
full workflow schema validation nor a certification of action safety, cloud trust,
runner integrity or runtime access.

## Operation and review

Run the installed command from a trusted environment. Never install or import code
from a target merely to scan it. Save stdout only to a trusted path separate from
the target. `.env` files are not loaded, and the project root `.env` is Git-ignored.
No model downloads, target writes, policy approvals, commits or publication are
performed by the application. Keep independent human review before merging changes.

See [AI architecture](ai-architecture.md) for transport/response details and
[remediation](remediation.md) for rule conditions and patch refusal cases. The
historical Rules.md review is in [progress](progress.md); it is not a claim of full
ASVS compliance or a guarantee that automated secret scanning detects all secrets.

## Day 3 comparison and output boundary

Comparison/check reuse the scanner and evidence engine with AI disabled. Their
trusted policies are closed JSON configurations, never automatically discovered
in HEAD. Incomplete analysis prevents successful decisions and verified finding
resolution. Snapshot, policy and review schemas are packaged with the wheel.
Jinja2 3.1.6 and jsonschema 4.26.0 are new pinned dependencies for escaped HTML
and strict contracts; existing dependency versions remain unchanged.

HTML uses no JavaScript or external resources, automatic escaping and a restricted
CSP. Explicit report writes are outside all targets, descriptor-relative and
exclusive; they refuse symlinks and overwrites. Empty snapshots can participate
in comparisons, with no_workflows status preserved separately from the decision.
See [threat model](threat-model.md), [policy trust](policy-engine.md), and
[dashboard output guarantees](dashboard.md) for current limits.
