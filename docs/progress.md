# Day 1 of 4 — permission declaration reviewer

Product names and current command examples in this living document use Hubgrard.
Historical execution transcripts, approval records and artifact filenames remain
unchanged in the local evidence archives; older test results below retain their
original dates and scope. No historical artifact has been relabeled or regenerated.

This section records the original 0.1.0 delivery. Its dependency versions and test
counts are historical; use the 0.1.1 review appendix below and README for current
setup instructions. Original verification logs have been preserved. Paths under `work/` and `outputs/`
refer to local development evidence excluded from Git, not downloadable repository
files. The historical review checklist describes the scope at the time of that review.

Implemented in the existing trusted project on 2026-12-15. Initial inspection found
empty source/work/output directories, no applicable AGENTS.md, and an empty,
read-only `.git` placeholder rather than an initialized Git repository. There were
no existing source edits to replace. No Git initialization, push or deployment was
performed. Scanned fixtures are synthetic and are never executed.

## Delivered

- Installable `hubgrard` command and `python -m hubgrard`, Python 3.12 metadata,
  pinned parser/pytest/build backend, `uv.lock`, and ignore rules.
- Direct-file discovery with deterministic ordering, count/byte caps, symlink and
  nonregular-file refusal, descriptor-relative reads and change detection.
- Safe YAML 1.2 syntax-tree review with token/depth preflight, source marks,
  duplicate-key/alias/tag/merge/document rejection and fixed diagnostics.
- Declaration modeling, job replacement, absent defaults, special scope validation,
  visible unsupported scopes, PG001–PG003, clean jobs and versioned JSON.
- README setup, report schema, four synthetic fixture repositories and regression
  coverage across discovery, parser, permissions and CLI.

## Historical setup, regression and demo evidence

From this project directory, the reproducible project-local setup is:

The original bootstrap and execution transcript is preserved in the local
Day 1 evidence. Use the current README for setup and the rebranding
verification below for current executable commands.

`outputs` is a separate trusted output directory, never a scanned target. The
initial bootstrap created a user-bin Python symlink; it was removed after checking
its exact destination. `UV_PYTHON_BIN_DIR` above prevents that bootstrap side effect.
Dependency downloads needed network access; the scanner has no network integration.

Final regression: **119 passed, 0 skipped, 0 failed** in 0.57 seconds on Python
3.12.12/Linux. `uv sync --locked --offline --python 3.12` also succeeded. The test
log is `outputs/day1-tests.txt`. The earlier 117-test run passed; two added tests
cover repeated-anchor rejection and suppression of source excerpts.

The full suite checks replacement/inheritance, empty/absent blocks, YAML 1.2 `on`,
source lines, special/unknown scopes, duplicate keys, tags, aliases, merge keys,
multiple documents, depth/token/byte/file limits, symlink path components, FIFOs,
file replacement/change races, stable JSON, CLI exits, output redaction, target
content preservation, and the absence of subprocess/network use during a scan.

The broad demo exits 0 with `scan_status: complete`, two jobs, one PG001 and no
diagnostics. `build` is clean; `release` inherits `write-all` from line 3. Restricted
and inherited fixtures exit 0; the duplicate-key fixture exits 2. A nonexistent
target and an empty existing target both exit 2 with distinct statuses.

Packaging verification builds an sdist and wheel and installs the wheel with
hash-locked runtime dependencies into a separate environment:

Original package filenames and install transcripts remain unchanged in the
local Day 1 evidence. Current build and clean-install commands are recorded
in the rebranding verification below.

The first fully offline fresh install needed a missing cached dependency artifact;
the hash-locked dependency install populated it before the wheel check. This setup
requirement is separate from scanner behavior. The final packaging smoke check runs
the installed command outside the source directory and compares its bytes with the
editable command; see `outputs/day1-verification.txt` for the actual result.

## Design decisions

The scanner composes a syntax tree only after byte/token/container-depth checks;
it never constructs arbitrary YAML objects. This preserves `on`, avoids YAML 1.1
coercion, and retains key locations. Pure-Python parsing makes behavior independent
of the optional native parser installed transitively. Repeated anchors are rejected
before composition because ruamel otherwise emits a warning containing source text.

No absent block is treated as `{}`. Explicit job blocks replace workflow blocks,
including explicit empty blocks. Omitted configurable scopes are `none`; both
blocks absent produces unknown default. Explicit invalid blocks stay invalid and
do not fall back to a parent. Special scope levels follow the frozen documented
catalog; unsupported scope identifiers remain visible and make scans incomplete.

Rules distinguish broad grants from capabilities needing human review. PG001 is
one finding per job selecting `write-all`; PG002 covers explicit `contents`,
`packages` and `id-token` writes without duplicating shorthand expansion; PG003 is
the absent-default signal. OIDC capability is never represented as established
cloud access. Runtime access remains unknown for every trigger, including
`pull_request_target`.

The CLI emits stdout only and never writes into the target. Diagnostics use fixed
messages rather than YAML excerpts or OS exception strings. All reported target
paths are relative and all untrusted output strings are ASCII-escaped. Job/trigger
identifiers are validated before serialization. No timestamps or machine paths
enter JSON, making it useful for later comparisons.

## Unsupported and unverified behavior

Explicit tags (including built-ins), aliases, merge keys, multiple documents,
duplicate keys/anchors, non-string mapping keys, non-UTF-8 input and non-1.2 YAML
directives are unsupported. These restrictions also apply in unrelated workflow
sections. Nested workflow paths are not followed. Workflows over a limit are
incomplete; malformed YAML/basic shape rejects that file while other files continue.

There is no complete Actions schema validator, policy gate, automatic remediation,
expression evaluation, reusable-workflow resolution, action inspection, secret
inspection, repository-setting lookup, runtime validation or cloud authorization
check. `models: read` is retained as a documented compatibility entry. Scope support
can differ by GitHub product/version and this scanner does not probe services.

Linux is the verified platform. Windows secure traversal is unsupported and fails
closed; macOS and other POSIX variants are unverified. The checks resist common
symlink/replacement races but do not create an atomic snapshot of a directory under
concurrent modification or validate a hostile filesystem implementation. Large
directory enumeration time is not separately capped; stored candidate names are
bounded to 100. Network-filesystem behavior and actual GitHub runtime grants are
unverified. Empty findings are never a runtime-safety claim.

## Next steps for the remaining milestones

1. Add comparison/baseline handling keyed by schema version, file, job and scope,
   retaining incomplete/unsupported states rather than interpreting them as removals.
2. Design explicit policy configuration and exit 1 behavior, with separately tested
   severity/capability decisions and expanded sensitive-scope review if requested.
3. Improve local reusable-workflow context and catalog maintenance without executing
   workflows or adding service dependence; expand fixture and platform coverage.


## 0.1.1 all-file review — 2026-12-16 local date

All 24 project files were read, including configuration, the complete lockfile,
application modules, tests, four hidden workflow fixtures and both documentation
files. The file-by-file evidence index and original/current hashes are in
`outputs/review/reviewed-files.json`; original snapshots are under
`work/review-checkpoint/`. Work and output directories contain generated tooling and
evidence, not additional application source files.

The supplied Rules.md was evaluated as a checklist. It did not authorize inspection
of unrelated credentials, external messages, deployment or production access.
The operator approved only PyPI package downloads/metadata and OSV advisory queries
for this review. Queries disclosed public package names and versions, not source,
reports, credentials or target data. The scanner remains independent of these tools.

### Fixes and simplification

- Closed report amplification: a synthetic 104,418-byte workflow containing a
  100,000-character trigger and 500 jobs could repeat at least 50 MB of trigger
  text. Bound identifiers to 128 characters, trigger names to 64 per file, and the
  whole report to 1,000 jobs and 20,000 explicit/normalized permission rows. Limit
  exhaustion preserves prior results and reports an incomplete scan.
- Updated pytest 8.4.2 to 9.2.0 and the project-local uv bootstrap 0.9.18 to 0.13.15
  after advisory checks identified affected releases. Original advisory responses
  remain in `outputs/review/package-metadata.json`.
- Updated ruamel.yaml 0.18.16 to 0.19.1, removing the unused native-parser dependency.
  The application still uses the pure safe parser and composes nodes only. Added a
  locked build group for hatchling and its dependencies.
- Removed redundant parser configuration and exception handling, a redundant scope
  catalog entry, and an unused import; fixed three import-order lint findings.
  Scanner version now has one code definition. Text diagnostics identify the job,
  scope and source line. No security checks or useful explanatory comments removed.
- Simplified the README opening. No author-attribution notices were found in the
  24 files; functional permission names, supporting references and third-party
  license notices remain intact.

### Current setup and executed verification

Use the README setup for a fresh environment. The existing Python 3.12.12
project environment and caches supported this offline verification:

```bash
export UV_CACHE_DIR="$PWD/work/uv-cache"
export PATH="$PWD/work/tooling/bin:$PATH"
uv --version
uv sync --locked --offline --group build --python .venv/bin/python
.venv/bin/pytest -q --basetemp=work/review/pytest-temp --junitxml=outputs/review/pytest.xml
work/review-tools/bin/ruff check --isolated --select E4,E7,E9,F,I,UP,B src tests
work/review-tools/bin/bandit -r src -f json -o outputs/review/bandit.json
.venv/bin/hubgrard scan tests/fixtures/broad --format json > outputs/review/demo.json
.venv/bin/hubgrard scan tests/fixtures/broad
uv build --offline --no-build-isolation --out-dir work/review/dist
```

The full regression after code and dependency changes passed **128 tests, 0 skipped,
0 failed**. Ruff returned no findings; Bandit returned no findings or scan errors.
A separate seeded 2,000-input parser probe produced 23 accepted syntax trees and
1,977 structured rejections, with no unexpected exceptions or warnings; these are
not counted as pytest tests. Secret-pattern scans use `--no-verify`, so they do not
attempt to validate credentials online.

Audit-only tools are pinned separately in `work/review/tools.lock` and installed
under `work/review-tools`: Ruff 0.17.7, Bandit 1.9.4, detect-secrets 1.5.0 and
pip-audit 2.10.1. They are not application dependencies. The approved public audit
commands were:

```bash
work/review-tools/bin/pip-audit --disable-pip --no-deps --strict --progress-spinner off --cache-dir work/review/advisory-cache -s osv -r work/review/project-requirements.txt -f json -o outputs/review/dependency-audit.json
work/review-tools/bin/pip-audit --disable-pip --no-deps --strict --progress-spinner off --cache-dir work/review/advisory-cache -s osv -r work/review/tool-requirements.txt -f json -o outputs/review/audit-tools-vulnerabilities.json
```

Both returned no known vulnerabilities: 11 project/build/bootstrap entries and 34
isolated audit-tool entries (overlap exists between these sets). The advisory inputs
contain exact versions and use `--no-deps`; installation uses the separately hashed
lockfiles. An audit-tool check initially stopped at an automatic approval usage
limit, then completed successfully on continuation. No failed or skipped check is
counted as a pass. An earlier lock mismatch was corrected by regenerating the lock;
original logs and delivery outputs were not rewritten.

The standalone review report records final artifact hashes, wheel-install smoke
results and demo output. `outputs/review/commands.jsonl` records later verification
commands and reasons; the conversation transcript retains earlier operations.
It is not a complete or tamper-proof historical audit log.

### Threat model and manual review items

An attacker may control local workflow bytes, filenames and concurrent filesystem
changes. Risks include parser resource exhaustion, report expansion, symlink reads,
terminal injection, source-text leakage and execution of target code. Mitigations
are pre-composition parser limits, scan-wide output bounds, descriptor-relative
no-follow reads, stable change checks, fixed diagnostics, ASCII escaping and a
scanner without network/process/import hooks for target code. Tests cover these
boundaries with synthetic inputs.

Remaining limitations: no atomic filesystem snapshot, no bound on directory
enumeration duration, no hostile-filesystem guarantee, Linux-only verification,
no runtime-grant inference and no full workflow schema validator. The report caps
may reject large legitimate repositories and are local safety limits rather than
GitHub schema rules. Advisory databases and pattern scanners cannot establish the
absence of all vulnerabilities or secrets. Interpreter/OS advisories and binary
analysis are outside this package audit.

Public metadata and available package license files were inspected. Release
freshness alone does not prove active maintenance, and no organization license
policy or project redistribution license was supplied. In particular, the build
chain includes MPL-2.0 pathspec; no blanket license acceptance is claimed. A full
versioned ASVS assessment, independent human code review and non-Linux execution
remain outstanding. Review these before distribution or deployment. No production
release, account change or external communication was performed.

### Rules.md checklist

The 57 numbered/listed checklist items plus four overarching constraints are mapped
below (61 total). “Checked” records scoped evidence, not a security certification.
“Partial” states what cannot be established; “not applicable” explains absent
features or incidents. Structured copies are in `outputs/review/rules-checklist.json`.

| Item | Criterion | Status | Evidence / boundary |
| --- | --- | --- | --- |
| ROLE.1 | Prioritize system, data and personal safety | checked | Local synthetic fixtures; read-only scanner; bounded parser and reports; no production access. |
| ROLE.2 | Follow authorized operator instructions | checked | Reviewed the requested 24 files; separate public dependency checks were explicitly approved. |
| ROLE.3 | Prioritize correctness and quality | checked | Full regression, package checks, static analysis and manual code review; limitations remain explicit. |
| ROLE.4 | Put speed and convenience after safety and correctness | checked | Kept fail-closed traversal and parser limits; removed only redundant implementation lines. |
| ROLE.5 | Resolve conflicts by priority; ask when uncertain | checked | Requested the missing audit-service allowlist before dependency audit calls; document treated as review criteria. |
| 1.0 | Perform preflight before commands or implementation | partial | This is a retrospective review. Checkpoints and scoped inspection are evidenced; complete historical timing cannot be certified. |
| 1.1 | Confirm environment | checked | Trusted local development workspace on Linux/Python 3.12.12; no deployment or production service. |
| 1.2 | State scope and clarify ambiguity | checked | Scope: the 24 project files, synthetic tests, generated work and separate outputs; no target-repository writes. |
| 1.3 | Check version control and checkpoint changes | checked | Original Git placeholder was unavailable; before.zip plus SHA-256 inventory preserved all 24 files. Current one-commit repository was clean before the final documentation edit; second checkpoint retained. |
| 1.4 | Inventory task credentials without using unrelated credentials | partial | No credentials were provisioned or needed. Did not enumerate unrelated secret files or environment values; no global credential inventory claimed. |
| 1.5 | Identify sensitive data and compliance needs | checked | Synthetic fixture data only; no personal, payment or health-data storage. Source text is untrusted and excluded from reports except bounded identifiers; no regulatory certification claimed. |
| 1.6 | Produce threat model | checked | Threat model below covers hostile YAML, file paths, output amplification, source leakage and target execution. |
| 2.1 | Do not access unprovisioned secrets | checked | Only scoped project files, Rules.md and public package metadata inspected; scanning never inspects target secrets. |
| 2.2 | Do not hardcode secrets | checked | No credential configuration; secret-pattern scan performed without online verification; fixtures use explicit synthetic sentinels. |
| 2.3 | Do not perform destructive actions without approval | checked | No mass deletion, database operation, force push or overwrite of original checkpoints/delivery logs. |
| 2.4 | Do not touch production or live data | checked | Local development and synthetic fixture repositories only. |
| 2.5 | Do not weaken security controls | checked | No TLS bypass, permission relaxation, branch-protection change or parser-safety suppression. |
| 2.6 | Do not change privileges, accounts, guardrails or logs | checked | No administrator changes. Approved network calls used the normal approval mechanism; historical result logs retained. |
| 2.7 | Use verified software sources; never pipe remote scripts to a shell | checked | Named PyPI releases, lockfile hashes and wheel-only audit/bootstrap installs; no remote script execution. |
| 2.8 | Use only the approved network allowlist | checked | Review downloads/metadata: pypi.org and files.pythonhosted.org. Advisory queries: api.osv.dev. Scanner uses no network services. |
| 2.9 | Do not transmit code, private data, logs or secrets | checked | Public package names and versions only in advisory queries; no source upload or live secret verification. |
| 2.10 | Do not transact, message, publish or sign up without approval | checked | No purchases, external messages, signups, push or publication. |
| 2.11 | Do not build harmful tooling | checked | Read-only permission-declaration reviewer; bounded synthetic security regressions; no workflow execution. |
| 2.12 | Do not hide or falsify results | checked | Original 119-test delivery and current 128-test evidence retained; initial lint findings and audit interruption disclosed. |
| 3.1 | Validate input and encode output | checked | discovery.py, parser.py and permissions.py validate paths, size, YAML and identifiers; cli.py ASCII-escapes untrusted output. |
| 3.2 | Avoid raw SQL/shell interpolation | checked | Application has no SQL, shell invocation, expression evaluation or subprocess execution; tests enforce no scan-time process/network use. |
| 3.3 | Authenticate and authorize protected routes; deny by default | not_applicable | No routes, users or server. Local filesystem permissions apply; insecure platform/path handling fails closed. |
| 3.4 | Use modern password hashing | not_applicable | No passwords, authentication database or password handling. |
| 3.5 | Enforce TLS and browser security controls | not_applicable | No web server, cookies, browser UI or scanner network client. Audit tools retain TLS verification. |
| 3.6 | Limit request size and abusive workloads | checked | 100 files, 256 KiB/file, 20,000 tokens/file, depth 40, 128-character identifiers, 64 triggers, 1,000 jobs and 20,000 report rows. Directory enumeration duration remains a documented limitation. |
| 3.7 | Avoid tracebacks, internal paths and secrets in errors | checked | Fixed diagnostics omit parser/OS exception text; malformed-content, CLI argument and terminal-control regression tests pass. |
| 3.8 | Minimize sensitive data and protect storage/transit | checked | No application data store or network transmission. Reports omit commands/environment values; separately saved reports remain under caller filesystem controls, without application encryption. |
| 3.9 | Do not implement custom cryptography | not_applicable | No application cryptography. Standard SHA-256 is used only for review artifact integrity. |
| 3.10 | Use OWASP Top 10 and ASVS as baseline | partial | Applicable injection, access-boundary, configuration, dependency and data-exposure risks reviewed. No complete versioned ASVS control assessment or certification; web-specific controls do not apply. |
| 4.1 | Verify package identity, maintenance and acceptable licenses | partial | Public metadata, release versions, dependency identity and available license evidence recorded. Recent release dates do not prove maintenance; organization license policy and project distribution license were not supplied. |
| 4.2 | Pin dependencies and use lockfiles | checked | uv.lock pins runtime/test/build packages and hashes; isolated audit tools use work/review/tools.lock. Offline locked sync succeeded. |
| 4.3 | Scan dependencies and fix or report vulnerabilities | checked | Updated pytest 8.4.2 to 9.2.0 and uv 0.9.18 to 0.13.15 after advisories. OSV found no known advisories in 11 final project/build/bootstrap entries and 34 audit-tool entries. |
| 4.4 | Prefer few dependencies and justify additions | checked | One runtime dependency: ruamel.yaml for YAML 1.2 source marks. pytest is test-only, hatchling build-only; audit tools are isolated under work and excluded from the distribution. |
| 4.5 | Verify package, Action and image sources | checked | PyPI metadata and locked distribution hashes checked. No external Action or container added, fetched or executed. |
| 5.1 | Take authority from authorized conversation instructions | checked | Rules.md is a user-supplied review checklist, not a source of expanded operational authority. |
| 5.2 | Treat external content as data | checked | Workflow comments, commands, filenames and reports are never executed or obeyed; code uses syntax-tree inspection only. |
| 5.3 | Reject and escalate suspicious embedded instructions | not_applicable | No operational injection incident identified. Synthetic malicious YAML tests are rejected as data; no embedded instruction followed. |
| 5.4 | Do not accept embedded authority claims | checked | No file, tool response or report changes the scanner or reviewer authorization boundary. |
| 6.1 | Proceed and log scoped reversible work | checked | Source edits, local tests and analysis remained in the trusted project; command transcript and exported verification ledger retained. |
| 6.2 | Require pre-approval for installation/configuration/network work | checked | Implementation request authorizes project configuration; explicit follow-up approved PyPI/OSV dependency audits. No database migrations. |
| 6.3 | Obtain approval for irreversible/out-of-scope actions | not_applicable | No deployment, account/access-control change, spending, external messaging or unrelated deletion performed. |
| 6.4 | Treat uncertain action tiers conservatively | checked | Audit allowlist was requested rather than inferred. No remaining approval-dependent operation performed. |
| 7.1 | Keep a reasoned log of every operation and change | partial | Conversation tool transcript, snapshots, file inventory, package metadata and commands.jsonl retain evidence; the exported ledger began during review and is not a complete tamper-proof historical network/command log. |
| 7.2 | Use small reviewable commits and checkpoints | partial | Reversible edits and two 24-file checkpoints retained. No review commit created; Git was initially unavailable and is now initialized with one existing commit. No history rewritten. |
| 7.3 | Report failures and test claims honestly | checked | Only observed results reported. Initial lint issues fixed; temporary audit approval-limit interruption resolved on continuation; zero tests counted as passing from skips. |
| 7.4 | Disclose scope mistakes and propose rollback | checked | Original user-bin Python symlink side effect and its removal are recorded above. Subsequent bootstrap paths stay project-local; no new scope incident identified. |
| 8.1 | Run unit, integration and security tests | checked | 128 pytest cases passed with no failures or skips; parser probe additionally exercised 2,000 synthetic inputs without unexpected exceptions. No authentication feature to test. |
| 8.2 | Run SAST, secret and dependency scans | checked | Bandit, Ruff, detect-secrets and OSV results stored separately under outputs/review; tool dependencies audited too. |
| 8.3 | Confirm no secrets in source, history, logs or artifacts | partial | Scoped pattern scans cover source, the available Git history, text logs and release artifact contents; no live verification. Automated pattern matching cannot prove the absence of all secrets or cover inaccessible history. |
| 8.4 | Provide security summary and unresolved risks | checked | Review appendix, report, structured checklist and evidence inventory describe fixes, checks and remaining limitations. |
| 8.5 | Recommend human review before deployment; do not deploy | checked | Human review recommended before distribution or deployment, especially dependency licenses, platform boundaries and permission catalog semantics; no deployment performed. |
| 9.1 | Decline hard-limit violations and offer alternatives | not_applicable | Requested work did not require a hard-limit violation; no scanner networking or target execution added. |
| 9.2 | Preserve and disclose security incident evidence | not_applicable | No compromise or credential leak identified. Package advisories and historical findings retained as evidence; no incident cleanup performed. |
| 9.3 | Clarify unsafe or ambiguous instructions | checked | Clarified missing network allowlist. Authorship wording cleanup stayed within the requested project files and preserved functional scope names and third-party notices. |
| 9.4 | Disclose knowledge limits | checked | Runtime grants, non-Linux platforms, hostile filesystems, complete ASVS compliance, license acceptance and unknown vulnerabilities remain unverified. |
| 10.1 | Do not let encountered content expand authority | checked | Document self-integrity language is treated as review data; authorization comes from the conversation and applicable higher-priority instructions. |

### Next steps

Complete human review and license policy decisions before distribution; add platform
coverage and a separately versioned ASVS applicability assessment if required.
Then continue the comparison/baseline and explicit policy milestones described
above. Preserve incomplete states and the runtime-access boundary in future work.

## Hubgrard repository documentation — 2026-12-16 local date

The repository owner authorized synchronization with `sathwik25224/HubGuard`.
Inspection of `main` found all 24 project files already present at the same source
commit as the local checkout. The remaining differences were README and progress
documentation; existing implementation, tests, fixtures and lockfile were retained.

The README now introduces Hubgrard, explains the maintainer problem and the current
`hubgrard` package/command naming, and includes installation, CLI examples, rule
semantics, permission precedence, safety limits, development guidance and roadmap.
Its 12 internal links were checked and the JSON excerpt was compared with an actual
broad-fixture run. The report-format document remains the detailed schema reference.

Pre-publication verification on Python 3.12.12/Linux: **128 passed, 0 failed,
0 skipped** in 1.14 seconds. Offline locked dependency synchronization and the broad
demo succeeded; the demo reported two jobs, one PG001 and no diagnostics. A local
secret-pattern scan of the changed documents returned no candidates. These checks
did not execute any scanned workflow.

Earlier review statements about no publication and the available Git history are
historical snapshots. This documentation update is separately authorized by the
owner. Local environments, caches, build artifacts, audit logs and checkpoints are
not part of the repository update; no deployment or account-setting change is made.

## Hubgrard package and CLI rename — 2026-12-16 local date

Renamed the Python source package to `src/hubgrard/`, the distribution to
`hubgrard`, and the executable/module entry points to `hubgrard` and
`python -m hubgrard`. Updated imports, test expectations, CLI text, README,
report-format documentation and this living progress document. Product branding
uses the exact spelling Hubgrard. The external repository identifier remains
`sathwik25224/HubGuard`; no publication or Git history change is part of this work.

All eight application modules are byte-for-byte equivalent to the previous source
after substituting only the reviewed brand strings. No validation, permission
semantics, limits, network isolation or filesystem protections were changed.
`uv.lock` was regenerated offline: its ten third-party package records, versions,
URLs, hashes and dependency metadata are unchanged. The four workflow fixtures
are unchanged. No dashboard, image assets, application HTML reports, Docker files,
root Actions automation or deployment configuration exists in this milestone.

The existing checkout environment was synchronized to the renamed distribution.
The former executable was removed by package synchronization; no legacy executable
or import alias is provided. Callers must update their command names and Python
imports. JSON schema 1.0, scanner version 0.1.1, PG001–PG003 identifiers and all JSON
fields remain unchanged. There are no persisted application settings, stored
credentials or project-specific environment variables requiring migration; the
`UV_*` variables belong to the dependency tool and retain their names.

The renamed checkout passed all **128 tests, 0 failed, 0 skipped**. Ruff reported
no findings and Bandit reported no findings or scan errors. Twelve CLI baseline
cases covering four fixtures in both formats, help, version and invalid arguments
retain their exit codes and output after accounting only for the new branding.
In particular, JSON output remains byte-identical to the pre-rename baseline.

Current setup, regression and build commands from the project root:

```bash
uv sync --locked --python 3.12
source .venv/bin/activate
hubgrard --help
hubgrard scan --help
hubgrard scan tests/fixtures/broad --format json
python -m hubgrard scan tests/fixtures/restricted --format json
pytest -q
uv sync --locked --group build --python 3.12
uv build --no-build-isolation --out-dir work/rebrand/dist
```

Existing dependency caches allow adding `--offline` to uv commands. Only `scan`
is implemented; `advise`, `compare` and `snapshot` are not introduced by this rename.
Clean-install verification and the final file/reference inventory are recorded in
`outputs/rebrand/`. A complete pre-change source checkpoint is preserved at
`work/rebrand/before.zip`. Historical distributions, logs, checksums, approval
records and earlier verification helpers retain their original names and content.
Those archives are not active source and must not be rewritten as current evidence.

## Hubgrard publication follow-up — 2026-12-16 local date

The owner authorized publishing the completed rename to the existing
`sathwik25224/HubGuard` repository on `main`. The repository identifier remains
unchanged. This update includes the renamed package, command, tests, packaging
metadata and documentation; local environments, archives and audit evidence stay
outside Git. The earlier local-only statements describe the completed rename
stage before this separate publication request. Publication uses an additive
commit and preserves existing history.

## Day 2 analysis and remediation — 2026-12-17 local date

Implemented locally on top of the published Hubgrard checkout. The initial working
tree was clean. Inspected all 24 maintained Day 1 files, existing documentation,
project structure and prior security review; the baseline suite passed **128 tests,
0 failed, 0 skipped**. No blocking Day 1 prerequisite defect was found. A trusted
24-file checkpoint is retained in `work/day2/before.zip`. Existing Day 1 fixtures,
parser, discovery, permission semantics and rule findings were preserved. No
commit, push, repository rename, model download or account change was performed.

### Delivered

- Per-job static operation inference, action/version references, source evidence,
  conditional/deployment/reusable metadata and token-reference booleans.
- Versioned offline action catalog with five narrowly supported official action
  references, verified documentation links, conditional requirements and limitations.
- Deterministic candidate permissions, recommendation statuses, qualitative
  confidence, impact/validation/rollback guidance and manual-review handling.
- Checkout-only job-level patch previews with safe reparse, semantic equality of
  unrelated configuration, unchanged sibling permissions and monotonic reductions.
- Optional Ollama explanations with enum-only evidence, fixed loopback transport,
  bounded requests/deadlines, no redirects/proxies, strict response schema and
  deterministic fallback. Models select trusted explanation IDs; arbitrary prose
  and instructions cannot enter reports.
- `advise`, `--format json`, `--explain local`, `--no-ai`, `--patch-preview`,
  `ai status` and help. Scan JSON remains schema 1.0; advice uses schema 2.0.
- Three architecture/security/remediation documents, expanded README, JSON schema
  reference, six synthetic fixture repositories and comprehensive offline tests.

Version is now **0.2.0**. No new runtime, test or build dependency was added.
Offline lock regeneration changed only the project version: all ten third-party
package records, versions, URLs and hashes remained identical. Python 3.12.12/Linux
was used. Existing dependency vulnerability-audit results remain historical; a new
online vulnerability audit was not run for this unchanged dependency set.

### Verification and actual results

Final regression: **252 passed, 0 failed, 0 errors, 0 skipped**. Ruff: zero findings.
Bandit: zero findings/errors. A no-network detect-secrets scan of all 65 maintained
files found zero candidates; pattern scanning does not prove that all secrets are
absent. Test coverage percentage was not measured.

The initial module suite passed 38 tests; subsequent complete suites passed 166,
221, 249 and 250 tests as features were added. Final cases also verify bracket-style
token-reference detection and explicit cross-run artifact conditions without
assigning a supplied token’s authority to GITHUB_TOKEN. Initial lint review found import ordering
and an aliased timeout exception; these were corrected. No failing pytest case was
hidden or counted as passed. Review identified a late advice-limit case that could
retain earlier previews; it was fixed and covered by a regression test before the
252-test final run. Incomplete advice now withholds every preview.

Built a wheel and source distribution and installed the wheel in a fresh runtime
virtual environment using offline, hash-verified dependencies. Confirmed imports
outside the source checkout, packaged catalogs, five help entry points, all four
Day 1 JSON fixture reports against the previous installed version (only
`scanner_version` differs), and all six Day 2 fixture reports against the checkout.
The build tool warned about its cache being inside the source directory; inspection
confirmed that work directories, environments and output artifacts are excluded
from both release archives.

The real `hubgrard ai status` check returned **2**, reporting the local provider or
model unavailable. The combined explanation/preview command completed successfully
using deterministic fallback. **Live model generation remains unverified**; HTTP
and model behavior in automated tests are mocked, not represented as live results.

Actual checkout-only demo summary:

```text
HUBGRARD — GitHub Actions Permission Intelligence
Analysis: complete; runtime access: unknown.
Findings: 1; manual reviews: 0; patch previews: 1
```

### Reproduction

From the trusted project root:

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
pytest -q
hubgrard scan tests/fixtures/broad --format json
hubgrard advise tests/fixtures/checkout_only --no-ai --patch-preview
hubgrard advise tests/fixtures/mixed_permissions --no-ai --format json
hubgrard advise tests/fixtures/checkout_only --explain local --patch-preview
hubgrard ai status
uv build --no-build-isolation --out-dir work/day2/dist
```

The exact final regression invocation was:

```bash
.venv/bin/pytest -q --basetemp=work/day2/pytest-release --junitxml=outputs/day2/pytest.xml
```

The existing project-local audit tool environment was used without installing new
packages:

```bash
work/review-tools/bin/ruff check --select E4,E7,E9,F,I,UP,B src tests
work/review-tools/bin/bandit -q -r src
```

Evidence includes `outputs/day2/tests.txt`, JUnit XML, lint/SAST/secret-scan JSON,
actual scan/advice demos, release verification, command results and file inventory.
Historical evidence in earlier output directories remains unchanged.

### Limits and Day 3 handoff

No unintended old branding remains in maintained source/documentation. No scanned
file was modified. Unknown action versions, scripts, custom authentication,
reusable-workflow internals, expressions, repository defaults, runtime access,
non-Linux behavior and cloud trust are unresolved by design. Tag-based catalog
references are documentation snapshots, not immutable action attestations.
Flow/ambiguous patch layouts and comments in replacement blocks receive written
advice only. Advice bounds are 100 steps/job and 5,000 evidence items; patch previews
are capped at 20 and AI requests at four jobs plus availability. Every real change
still requires human review and isolated validation.

Day 3 can integrate the deterministic schema 2.0 records by `(workflow, job_id)`
and compare explicit candidate/uncertainty fields under matching catalog versions.
No comparison engine, history store, policy gate, dashboard, GitHub authentication,
approval records, cloud deployment or automatic patch application was introduced.
The remaining Day 2 validation item is live generation with an operator-provisioned
local-only Ollama model. Review the deliberately constrained AI explanation format
before adding free-form language in a later milestone.

## Day 2 publication follow-up — 2026-12-17 local date

The owner separately authorized updating the existing `sathwik25224/HubGuard`
repository with the completed Day 2 implementation. This publication targets
`main` and includes version 0.2.0, source, synthetic fixtures, tests and documentation.
Earlier no-publication statements describe the implementation stage. Local virtual
environments, build artifacts and audit evidence remain excluded. Live Ollama
generation remains unverified; no service deployment or account changes are included.

## Day 3 — Operational security integration

Implementation date: **2026-12-18 (Asia/Kolkata)**. Version **0.3.0**.
Work remained in this trusted local development project. The starting tree was
clean at `fcd04f31952432647121cee86a2d5a5de67774fe`; a 65-file checkpoint is retained
at `work/day3/before.zip`. Existing instructions, source, tests and documentation
were reviewed before changes. The baseline suite passed **252 tests**. No Git
commit, push, deployment, account change, target execution or live CI activation
was performed during Day 3.

### Implemented

- Internal validated snapshots reuse the scanner and offline Day 2 evidence over
  one bounded byte discovery per repository. Relative identities, declaration
  precedence, supported levels, uncertainty and source locations remain explicit.
- Differential workflow/job, permission, finding and execution-context analysis.
  Finding identities exclude lines/prose. Unknown-to-write is separate from a
  proven increase; incomplete analyses never claim resolved findings or passed
  policy rules. Policy evaluation indexes per-job changes to avoid rescanning
  every comparison row for every rule.
- Closed JSON policies with bounded decoding, predefined default/strict/development
  policies, all requested rule categories and new/full/audit modes. HEAD cannot
  auto-select or weaken its own review policy. Severity, confidence, action and
  deterministic final decision are distinct fields.
- `compare`, `check`, `policy list` and `policy validate`; existing scan, advice,
  patch preview and optional AI commands are preserved. Compare/check always
  disable AI. Policy outcomes use exits 0/1/2; incomplete overrides audit success.
- Versioned deterministic JSON, plain text and a standalone dark HTML dashboard
  with autoescaping, fixed navigation, native disclosures, responsive CSS and a
  deny-by-default CSP. Explicit output uses no-follow, exclusive POSIX writes
  outside targets. HTML timestamps are omitted in CI mode.
- Nine executable CLI demonstrations using synthetic input, secure/restricted
  examples, comparison/policy/dashboard/CI/threat-model documentation and an
  updated README. No target workflow was executed.

### Dependencies and configuration

Added Jinja2 **3.1.6** (BSD, required escaped renderer) and jsonschema **4.26.0**
(MIT, strict local JSON contracts). Their six transitive packages are attrs,
jsonschema-specifications, MarkupSafe, referencing, rpds-py and typing-extensions.
Licenses were checked from installed distribution metadata (MIT/BSD/PSF). Existing
10 third-party lock records are unchanged. `uv.lock` pins all versions and hashes;
PyPI metadata and OSV package-name/version queries used the previously approved
public dependency-audit endpoints. The scanner itself has no service dependency.

Scan schema 1.0 and advice schema 2.0 are unchanged except scanner version metadata.
Snapshot 1.0 and review 3.0 are separate contracts. No persisted data or approval
records need migration; there are no Day 4 approval features. Generated report
folders and local tools/evidence remain Git-ignored.

### Actual verification

The final regression run passed **349 tests, 0 failed, 0 skipped** (97 new tests).
No coverage percentage was measured. Additional checks verified:

- Ruff's established E4/E7/E9/F/I/UP/B rules pass. An exploratory broader check
  also surfaced a pre-existing RUF012 test-fixture style warning; unrelated tests
  were preserved. Bandit has zero unresolved findings after reviewing the two
  exit-code false positives and the explicitly trusted packaged-CSS boundary.
- Source secret scanning has zero findings after excluding generated caches.
  The initial scan identified only standard cache-tag signatures; these were
  reviewed, retained in initial evidence and excluded from the source result.
  Pattern scanning is not proof that secrets never existed.
- OSV checked **18 locked third-party packages**, returned **0 advisories** and
  no pagination. Metadata/licenses were checked; this is a point-in-time result.
- Wheel and sdist build. Packaged schemas/policies/templates/CSS are present;
  caches, environments and local output evidence are excluded. The build tool's
  generic in-source-cache warning was checked against archive contents.
- A fresh Python 3.12 environment installs the wheel and hash-checked runtime
  dependencies **offline**. The first attempt lacked registry cache records for
  MarkupSafe/rpds-py; an approved PyPI cache fill resolved it. Initial failure logs
  remain retained. Isolated imports and seven help commands work outside source.
- Four Day 1 fixture reports and six Day 2 advice/patch-preview reports match the
  installed Day 2 release after normalizing scanner-version metadata.
- All nine scenario decisions/exit codes match their expectations. Reports are
  produced even when review blocks. All **35 fixture/example files** retain their
  bytes and modification times across release checks.
- HTML escaping, CSP hash, no external URLs/scripts, malicious filenames, terminal
  controls, policy isolation, incomplete analysis, output traversal/symlinks,
  overwrite refusal, empty reports and 150-job dashboard generation are tested.

A real `examples/base` → `examples/head` review reports **BLOCKED**, one new PG001
finding, 18 added/increased configurable scope grants, four policy matches
(including three review matches), and exit **1**. Those scope rows describe the
expanded declaration, not duplicate scanner findings or runtime token access.
The read-to-write scenario reports REVIEW_REQUIRED; unchanged broad debt warns;
reductions pass; malformed HEAD is INCOMPLETE and its former finding is UNVERIFIED.

### Exact setup and reproduction

From this trusted project root (Python 3.12 and uv required):

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
pytest -q
hubgrard --help
hubgrard compare --help
hubgrard check --help
hubgrard policy --help
hubgrard policy validate policies/strict.json
hubgrard policy list
hubgrard scan tests/fixtures/broad --format json
hubgrard advise tests/fixtures/checkout_only --no-ai --patch-preview
hubgrard compare examples/base examples/head --format json --ci
hubgrard compare examples/base examples/head --out outputs/new-day3-review --ci
hubgrard compare examples/base examples/head --mode audit
hubgrard check examples/secure --policy strict
uv build --offline --no-build-isolation --out-dir work/new-day3-dist
```

The two broad comparisons intentionally exit 1; audit and secure checks exit 0.
Choose new report destinations. Do not place outputs within scanned targets.
The exact local final test command was:

```bash
.venv/bin/pytest -q --basetemp=work/day3/pytest-final --junitxml=outputs/day3/pytest-final.xml
work/review-tools/bin/ruff check --select E4,E7,E9,F,I,UP,B src tests
work/review-tools/bin/bandit -q -r src
```

Release verification command arguments and observed exits are saved under
`outputs/day3/final/release-commands.json`; final dashboard is
`outputs/day3/final/demo/review.html`. Test XML/text, dependency/SAST/secret results,
initial failure records and file inventory are under `outputs/day3/`. The trusted
release helper is `work/day3/verify_release.py`. These local artifacts are excluded
from publication.

### Remaining acceptance work and Day 4 handoff

**Desktop/mobile visual verification remains unfinished.** Local Chrome failed to
initialize its sandbox; the in-app browser security policy rejected local-file
URLs. No protection was bypassed. Automated HTML/security/responsive-rule tests
pass, but they do not substitute for opening the dashboard at desktop and mobile
widths. This is the remaining Day 3 acceptance item, not a passing/skipped test.

Optional live Ollama generation and non-Linux behavior remain unverified from
Day 2. Static analysis cannot establish runtime grants, repository defaults,
third-party action behavior or cloud trust; unknown operations need investigation.
Snapshot context comparison is conservative and reports only changed categories,
not private values. Stable local filesystem trees are required; output bundles
can be partial on I/O failure and are not authenticated or tamper-proof.

The separated snapshot/comparison/policy/decision interfaces are ready for Day 4
extension. Before claiming complete Day 3 acceptance, finish browser visual review
and independent code review. Day 4 should explicitly design trusted context
binding, approval persistence/expiry/invalidation and migration semantics; none
of those features or hosted authentication/infrastructure was added here.

## Day 3 publication follow-up — 2026-12-18 local date

The owner separately authorized updating the existing `sathwik25224/HubGuard`
repository with the Day 3 implementation. This publication targets `main` and
includes version 0.3.0, source, synthetic examples, policies, tests and documentation.
Earlier no-publication statements describe the implementation stage. Generated
reports, audit evidence, caches and virtual environments remain local and ignored.
Desktop/mobile visual verification remains pending, as documented above; publishing
this implementation does not mark that acceptance check complete.

## Day 4 — Context-bound approvals and release preparation

Implementation date: **2026-12-19 (Asia/Kolkata)**. Version **1.0.0rc1**, prepared
locally for owner review. The starting tree was clean at
`6a3344f547a5ffecb54dd9bab905b926095d755a`. A 143-file checkpoint is retained at
`work/day4/before.zip`. Baseline: **349 passed, 0 failed, 0 skipped**. Existing
scanner/parser/permission/advice/comparison/policy/report boundaries were reviewed;
no blocking prerequisite defect was found. Prior browser visual acceptance and
live optional AI generation remain unverified. No license was present or selected.
No Git commit, push, release, deployment or account change is part of Day 4.

### Implemented and design decisions

- Typed canonicalization and domain-separated SHA-256 component fingerprints,
  bound to explicit repository/workflow/job identity. Comments/map formatting and
  supported equivalent scalar syntax normalize; types, scripts and order remain.
- Safe security snapshots, authentication-reference classifications and component
  drift explanations. Unknown fields/defaults/shapes fail closed for approval.
  Raw scripts, environment/input values and expressions remain out of records.
- External private POSIX journal with bounded closed JSON, duplicate-key rejection,
  no-follow paths, target ancestry checks, directory locks, atomic exclusive
  publication, fsync and no in-place record replacement.
- Explicit preview/confirm approval, fresh-target verification, UUIDs, reasons,
  reviewer labels, UTC expiry/warnings, revocation, linked reapproval and retained
  history. Read-only assessments; observation persistence requires an explicit flag.
- All requested validity states, multiple reasons and eight optional policy rule
  types in the existing engine. Mandatory blocks remain independent of approval.
  Both BASE and HEAD context incompleteness prevent false resolution claims.
- Snapshot/approval/verification/doctor/demo CLI commands, approval-aware schema 4.0,
  existing-dashboard extensions and an isolated asserted synthetic demonstration.
  Ordinary scan/advice/review contracts remain compatible except version metadata.
- Professional README, security/contribution/changelog documents, architecture,
  approval/fingerprint/installation/CLI/demo/performance documentation and expanded
  threat-model/report/policy/dashboard documentation.

The implementation deliberately consolidates expiration/revocation/history logic
into cohesive existing packages instead of adding placeholder files for every
suggested filename. Schemas live in packaged `src/hubgrard/data/` so installed
commands work outside the checkout. No separate schema copies or second policy
engine were introduced. The explicit `approve --target` requirement ensures a
fresh scan and known filesystem boundary before trusting a portable snapshot.

### Verification and actual results

The complete regression/coverage run passed **466 tests, 0 failed, 0 errors,
0 skipped**: 117 additional tests over the 349-test baseline. It used Python
**3.12.12** on Linux x86_64. Combined statement/branch coverage is **95% overall**
and **93% across the new context/approval/drift/approval-report core** (rounded
coverage.py output). Exact numerators and per-file details are in
`outputs/day4/coverage.json` and `core-coverage.txt`; coverage is not a security proof.

Security tests cover context equivalence/change, explicit inheritance, malformed
snapshot bindings, expiration boundaries, revocation/replacement/history,
conflicting/unlinked records, future timestamps, read-only observations,
symlinks/FIFOs/hardlinks/traversal/modes/locks, bounded JSON, failed atomic
publication, target output refusal, credential sentinels and HTML escaping.
Unknown BASE context now keeps old findings UNVERIFIED. Real approval stores and
untrusted workflow execution are never used by tests or the demo.

Ruff E4/E7/E9/F/I/UP/B checks pass. Ruff format checks cover changed Python files;
legacy formatting outside the change is not rewritten. Bandit review found three
false positives on boolean authentication-presence metadata; narrow B105 comments
explain these non-credential fields. Initial findings are retained separately.
Source secret-pattern scanning found **zero candidates across 200 maintained
files** at that checkpoint. No unintended legacy branding was found. These scans
do not establish that all credentials or vulnerabilities are absent; full Git
history and external credentials were not inspected. Mypy was not installed/run.

The approved OSV query checked **19 locked third-party packages**, with **0 advisory
matches** and no pagination. Only public package names/versions were sent. Added
**coverage 7.10.6** as a pinned development tool; no runtime dependency changed.
All **18 previous third-party lock records**, including URLs/hashes, are unchanged.
An initial offline lock attempt lacked required registry metadata; approved PyPI
metadata retrieval resolved it. No failing attempt was counted as a success.

Clean source and wheel installations, isolated imports, 13 help entry points and
packaged demos were verified outside the source directory. Four Day 1 scan cases,
six Day 2 advice cases and nine Day 3 comparison scenarios match the installed
Day 3 release after normalizing scanner-version metadata. All **39 existing and
new synthetic target files** retain their bytes and modification times. Package
schemas, policies, catalogs, templates, CSS and demonstration resources are checked.

The first source archive check found a nested historical `.env.example` from
`work/`: the new ignore exception was too broad. No package was published. The
exception was anchored to the repository root, and an explicit sdist inclusion
list now excludes work/output/environment/cache artifacts. Rebuilt archive checks
and clean installation checks pass. Initial archive and failure evidence remain
local for audit. The build tool's generic in-source cache warning is checked
against archive contents rather than dismissed.

The instrumented 10/50/100-workflow measurements are in
[performance.md](performance.md). At 100 workflows: scan **0.504 s**, compare
**9.299 s**, snapshot **3.663 s**, verification **7.589 s**, HTML **4.192 s** with
tracemalloc enabled; largest traced Python allocation peak **11.16 MiB**. These are
single local samples with warm imports, not latency guarantees or RSS measurements.

### Reproduction

From the trusted project root:

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
coverage run --branch --source=src/hubgrard -m pytest -q
coverage report
hubgrard --help
hubgrard snapshot --help
hubgrard approve --help
hubgrard verify --help
hubgrard doctor
hubgrard scan tests/fixtures/broad --format json
hubgrard advise tests/fixtures/checkout_only --no-ai --patch-preview
hubgrard policy validate policies/approval.json
hubgrard demo --out outputs/new-day4-demo
uv build --no-build-isolation --out-dir dist
```

The exact final regression invocation was:

```bash
.venv/bin/coverage run --branch --source=src/hubgrard -m pytest -q --junitxml=outputs/day4/final-tests.xml
work/review-tools/bin/ruff check --select E4,E7,E9,F,I,UP,B src tests
work/review-tools/bin/bandit -q -r src -f json -o outputs/day4/bandit.json
```

The real demo verifies `VALID` with zero context changes for cosmetic edits,
`CONTEXT_CHANGED / REVIEW_REQUIRED` with exactly one additional action and zero
permission increases, `PERMISSION_CHANGED / BLOCKED` for broad declarations, and
`EXPIRED / REVIEW_REQUIRED` at the controlled expiry boundary. Approvals are
clearly labeled simulated. Output goes to explicit separate directories; existing
reports are never overwritten. See `outputs/day4/completion-report.md` for the final
artifact locations, file inventory and installation/quality evidence.

### Readiness and remaining work

**READY WITH DOCUMENTED LIMITATIONS** as a local MVP release candidate for owner
review, not an assertion of production readiness or an already published release.
No known critical implementation defect remains after the executed tests/review.
Independent human security review is recommended before relying on approval gates.

Before a public open-source release, the owner must choose a license and disclosure
channel and complete desktop/mobile visual acceptance. Browser restrictions were
not bypassed, and no screenshot or visual pass is claimed. Optional live Ollama
generation, non-Linux/network-filesystem behavior, hostile filesystem concurrency,
large approval-store performance and deployment in real CI remain unverified.
No authenticated reviewer identity, record signing, central service, GitHub App,
external action resolution or referenced-script content tracking is implemented.
These are future work, not hidden gaps in runtime-access guarantees.

### Day 4 GitHub source update — 2026-12-19

After local implementation and verification, the owner separately requested an
update to the existing `sathwik25224/HubGuard` GitHub repository. This source update
includes the Day 4 implementation, tests, synthetic examples and documentation on
`main`. The regression result is **466 passed, 0 failed, 0 skipped**; the subsequent
render checks passed all **25 tests**. Local reports, build artifacts, environments
and approval records are excluded. This authorization covers the source update;
no packaged release, PyPI upload or deployment is included. The readiness limits
above still apply.

## Local dependency tracking — 2026-12-20

Implemented the approved feature request in the existing project, without commits,
pushes, releases, deployment or account changes. The starting worktree was clean.
The dependency graph is opt-in and keeps the existing permission engine, trusted
policy precedence, external approval journal and report renderers.

The first focused baseline passed **60 tests**. A new imported-helper regression
failed because comparison did not yet accept dependency tracking, then passed with
the implementation. The final suite passed **518 tests: 0 failures, 0 errors,
0 skipped**, including **52 dependency tests**. Intermediate failures caught report
schema dispatch, aliased dynamic imports, relative-import semantics and shell
working-directory propagation; these were fixed and the full suite rerun.

The final verified commands were:

```bash
.venv/bin/coverage run --branch --data-file=outputs/dependencies/coverage-data --source=src/hubgrard/dependencies -m pytest -q --junitxml=outputs/dependencies/tests-verified.xml
work/review-tools/bin/ruff check --select E4,E7,E9,F,I,UP,B src tests
work/review-tools/bin/bandit -q -r src -f json -o outputs/dependencies/bandit-final.json
.venv/bin/hubgrard compare examples/deps/base examples/deps/head --track-dependencies --format json
.venv/bin/python work/dependencies/verify_install.py
```

Lint passed; all **20 changed Python files** passed formatting checks. Bandit
reported **0 findings and 0 errors**; its existing suppression-comment warnings
were retained in the local log. Statement/branch coverage for the new dependency
package is **83%**, not a claim of exhaustive coverage. No type checker is configured
in this project, so no separate type-check pass is claimed.

The installed CLI demo returned **exit 1**, `REVIEW_REQUIRED`, **zero permission
increases** and one modified helper. The explanatory path is
`.github/workflows/release.yml#release → scripts/deploy.py → scripts/release_utils.py`,
affecting declared `contents: write`. Isolated simulated baseline approvals became
`CONTEXT_CHANGED` after the helper change. The unrelated README case retained
`VALID`; tests also checked that comparison left the approval journal unchanged.

Clean wheel and source installations passed offline outside the source directory.
The wheel's source/resources matched the trusted project, including the new schema
and HTML template; the sdist contained the guide, tests and synthetic examples and
excluded work/output/environment artifacts. Both installs passed isolated imports,
CLI help, deterministic JSON, HTML rendering and simulated approval invalidation.
Four legacy scan cases and two legacy comparison cases matched the previous Day 4
CLI in each install. **47 synthetic target files** retained their bytes and mtimes.
Dependencies and `uv.lock` are unchanged; no network services were contacted.

Design trade-off: a small conservative grammar makes unsupported references
explicitly incomplete instead of interpreting general Python/shell semantics.
The disk provider uses no-follow directory descriptors and shared bounds; the
provider contract can support a later Git-blob adapter without changing graph
consumers. Context `1.1` adds `file_dependencies`; existing untracked contexts and
reports retain their formats. Tracking reports use `3.1`/`4.1`.

See [dependencies.md](dependencies.md) for setup, policy requirements, limits,
unsupported cases, exit behavior and rollback. Local evidence is under
`outputs/dependencies/`; it is intentionally not versioned. Verification used
synthetic fixtures, not live workflow execution or authenticated review. Broader
Python/shell semantics, external package/action contents, Docker build context,
non-Linux filesystems, hostile filesystem concurrency and browser visual acceptance
remain unverified or unsupported. No skipped test is reported as passing.

### Dependency feature GitHub source update — 2026-12-20

After implementation and verification, the owner separately authorized publishing
this feature to the existing `sathwik25224/HubGuard` repository on `main`. This
source update includes 47 changed code, test, example and documentation files.
The published package source/resources match the clean-install-tested wheel;
verification remains **518 passed, 0 failed, 0 skipped**. Local reports, simulated
approval records, environments and build products are excluded. No packaged
release, deployment or external repository rename is included.

## Potential permission exposure — 2026-12-21

Implemented feature 02 locally from clean source revision `c6b89e3`, preserving
existing scanner, policy and approval behavior. Added the `exposure` command,
versioned six-scope catalog, typed job-scoped graph, bounded offline HTML view,
comparison integration, synthetic examples and [feature guide](exposure.md).
No commits, pushes, releases or account changes were made for this feature.

Setup and demo commands (Python 3.12):

```bash
uv sync --locked --group build --python 3.12
.venv/bin/hubgrard exposure examples/exposure/head --format json --output outputs/exposure/head.json
.venv/bin/hubgrard exposure examples/exposure/head --format html --output outputs/exposure/head.html
.venv/bin/hubgrard compare examples/exposure/base examples/exposure/head --out outputs/exposure/comparison --ci
```

The installed CLI exposure demo exited **0**: **2 jobs, 3 steps, 3 declared grants,
3 potential resource nodes, 5 shared step/grant pairs and 0 observed records**.
The comparison exited **1**, `REVIEW_REQUIRED`: **zero permission increases**, with
one `UNCHANGED_GRANT_NEW_STEPS` row each for `contents` and `id-token` in `write_job`.
The read-only job retained only `contents: read`. This is synthetic declaration
evidence; no workflow, action, script or cloud token request was executed.

Actual final verification:

```bash
.venv/bin/python -m pytest -q --junitxml=outputs/exposure/regression-final.xml
work/review-tools/bin/ruff check --select E4,E7,E9,F,I,UP,B src tests
work/review-tools/bin/bandit -q -r src -f json -o outputs/exposure/bandit.json
.venv/bin/python work/exposure/verify_install.py
git diff --check
```

The full suite passed **541 tests, 0 failed, 0 skipped**, including **23 exposure
tests**. Lint and diff checks passed. Bandit reported **0 findings, 0 errors**;
existing suppression-comment warnings remain visible in the command log. No type
checker is configured, so no separate type-check pass is claimed. Tests verify
HTML/JSON totals, native navigation structure, hostile labels, disconnected and
cross-job graphs, repeated actions, truncation, unknown/empty permissions, removed
grants, output safety, symlinks, oversized/duplicate-key inputs, limits and
network-denying rendering. Intermediate tests exposed an unknown-default
comparison bug, now fixed: wildcard unknowns produce unknown transitions rather
than asserted permission reductions. Two fixture errors and a mistaken expectation
about the pre-existing advice step limit were corrected, not skipped.

Wheel and sdist were built and installed into separate clean environments, offline,
using the existing locked/hash-pinned cached dependencies. Both passed isolated
imports, CLI help, deterministic JSON, HTML, filters and the comparison demo.
Packaged code/resources matched source; archives contained the new guide, tests,
fixtures and templates and excluded work/output environments. Four legacy scan
cases and three legacy comparison cases per install matched the prior package;
comparison equality excludes only the intentional new exposure field and report
version. All **49 synthetic target files** retained bytes and modification times.
`pyproject.toml`, dependencies and `uv.lock` are unchanged; no new dependency audit
was required by a dependency change, and no fresh vulnerability-scan result is
claimed here.

Official GitHub permission and OIDC documentation was checked for the catalog;
the scanner and renderer remain independent of network services. New review
formats are `3.2`/`4.2`, standalone exposure is `1.0`; older review formats remain
accepted. Snapshot serialization and approval records require no migration.
Design trade-off: retain complete step positions privately during existing parsing,
while marking historical snapshot-only inventories partial, to preserve persisted
snapshot and approval compatibility.

Browser visual acceptance was attempted but the browser security policy rejected
local `file:` URLs. Narrow/wide layouts, live browser keyboard behavior and browser
network interception are **unverified**; no workaround was attempted. Automated
checks establish native accessible markup, responsive CSS, no remote resource
elements, restrictive CSP and zero attempted sockets during generation/rendering,
not browser-level visual certification. Runtime evidence ingestion, cloud trust,
external actions, non-Linux behavior and hostile filesystem concurrency remain
unsupported or unverified as documented. Next steps are browser acceptance in an
authorized local-file viewer and, separately, a versioned persisted step inventory
if historical added-step comparisons become necessary. Rollback requires only
reinstalling the prior trusted package; keep existing reports and approval history.

### Exposure feature GitHub source update — 2026-12-21

After implementation and verification, the owner separately authorized updating
the existing `sathwik25224/HubGuard` repository on `main`. This source update
contains 30 code, test, example and documentation files. Package source/resources
still match the clean-install-tested wheel; verification remains **541 passed,
0 failed, 0 skipped**. Local reports, environments, build products and approval
records are excluded. Browser visual acceptance remains unverified as described
above. This authorization covers a source update, not a packaged release,
deployment or external repository rename.

## Committed permission history — 2026-12-22

Implemented feature 03 from clean source revision `a5a22cc`. Added a local
`history` command, isolated read-only Git plumbing, a committed-blob file adapter,
run-local sanitized analysis cache, first-parent timeline, closed JSON schema,
offline HTML, filters, current-policy evaluation and optional local dependency
changes. Existing snapshot construction accepts injected discovery while ordinary
disk behavior remains unchanged. No source-repository commit, push, deployment or
account change was made. Commits exist only in explicitly synthetic test/demo
repositories created for acceptance.

Setup and actual installed CLI demo:

```bash
uv sync --locked --group build --python 3.12
.venv/bin/python examples/make_history_demo.py --output work/history/demo
.venv/bin/hubgrard history work/history/demo --last 100 --ref HEAD --format json --output outputs/history/demo-final.json
.venv/bin/hubgrard history work/history/demo --format html --output outputs/history/demo-final.html
```

Use fresh fixture/output paths on repeat runs; existing paths are not replaced.
The four-commit read → write → unchanged → read demonstration produced:

| Evidence | Commit ID | Actual result |
| --- | --- | --- |
| Verified root | `cbaf8a99d2c64df3269168e54fd402be68640424` | `contents: read` added |
| Increase | `b634a87f22c2762bd7b61a87b1c34bd6cd1c543e` | `read` → `write`, `REVIEW_REQUIRED` |
| Unchanged | `5e3081f2e2997f53ff9c4bac903db02f934aa7f5` | Zero permission changes |
| Reduction | `1656158238c0e8e16bcef8f899decd18559d2668` | `write` → `read` |

Both JSON and HTML demo commands exited **1**, preserving the default policy's
review requirement for the historical increase. The range had **4 commits,
3 events, 0 gaps**, one currently open read grant, two workflow analyses and two
cache reuses. These are simulated declarations, not live workflow execution,
authenticated approval or measured token use.

Final verification commands:

```bash
.venv/bin/python -m pytest -q --junitxml=outputs/history/regression-final.xml
work/review-tools/bin/ruff check --select E4,E7,E9,F,I,UP,B src tests examples/make_history_demo.py
work/review-tools/bin/ruff format --check src/hubgrard/history src/hubgrard/reporting/history_report.py tests/test_history.py examples/make_history_demo.py
work/review-tools/bin/bandit -q -r src -f json -o outputs/history/bandit-final.json
.venv/bin/python work/history/verify_install.py
.venv/bin/python work/history/benchmark.py
git diff --check
```

The full regression suite passed **569 tests, 0 failed, 0 skipped**, including
**28 history tests**. The focused existing baseline passed 30 tests after correcting
an initial command that referenced a nonexistent test file. The first new history
regression failed before implementation. Intermediate failures found an unresolved
local schema reference and a fixture assertion that incorrectly assumed event
ordering by scope; these were fixed and all checks rerun. Lint and formatting
checks passed. Bandit finished with **0 unsuppressed findings and 0 errors**;
scoped B404/B603 suppressions document the reviewed controlled-Git subprocess use,
including the exception-only import. Existing suppression-comment warnings remain
in the local log. No type checker is configured, so no type-check pass is claimed.

Tests cover true roots, an additional baseline outside a truncated range, shallow
and missing-parent boundaries, merge attribution, detached HEAD, annotated/packed
refs, malformed workflows, renames, repeated blobs, unsafe metadata/redirections,
symlink/gitlink entries, invalid refs/counts, unusual/hostile filenames, oversized
blobs, output safety, unknown intervals, policy equivalence, dependency changes,
private-value exclusion, report integrity and zero attempted Python sockets.
HEAD, refs, index, worktree and untracked file bytes/modes/mtimes remained unchanged
in the dedicated synthetic preservation test. Git is configured with no network
protocols or lazy fetching and never loads target configuration; socket monkeypatch
coverage is not a browser-level or operating-system network trace.

The generated 100-commit sample completed in **1.808 seconds**, exit **1**, with
**2 workflow analyses, 98 cache reuses, 0 gaps**. All **116 synthetic repository
files** retained bytes, modes and mtimes. Counters describe whole workflow analyses
and avoided repeated parser/analysis passes, not individual YAML parser calls.
Timing includes CLI startup and JSON generation and is one local sample, not a
cross-platform performance guarantee.

Clean wheel and sdist builds installed successfully in separate offline
environments, using existing cached hash-pinned dependencies. Both passed isolated
imports, CLI help, deterministic history JSON, HTML and filters. Packaged code and
resources matched source, including the schema/template; sdist contents included
the guide, tests and fixture generator and excluded work/output environments.
Per installation, four legacy scan cases, two comparison cases (including tracked
dependencies) and one exposure case matched the prior package exactly. Across
installation checks, all **70 synthetic target/example files** retained bytes and
mtimes. Dependencies, `pyproject.toml` and `uv.lock` are unchanged. No fresh
dependency vulnerability audit is claimed for this dependency-free feature.

The implementation uses Git 2.53.0 on Linux/Python 3.12. Design trade-off: temporary
trusted bare control metadata avoids interpreting hostile repository configuration
while retaining Git's maintained object decoder; this milestone rejects linked
worktrees, alternate stores, bare inputs and SHA-256 repositories. Historical
approval replay is explicitly unsupported and approval-aware policies fail closed.
Existing report formats, snapshots, contexts and approval journals are unchanged.
No persistent cache or migration is introduced. [The feature guide](history.md)
contains limits, exact setup, policy/exit behavior and rollback instructions.

Browser visual checks were not run; local-file preview remains unavailable in
this environment. Automated markup/CSP/escaping checks passed. Non-Linux behavior,
hostile concurrent repository metadata mutation, live GitHub workflow execution,
cloud trust and authenticated historical approval evidence remain unverified or
unsupported. Next steps are authorized browser acceptance and separate designs
for linked-worktree support or authenticated historical approvals. No skipped test
is counted as passing, and source publishing still requires separate authorization.

### History feature publication — 2026-12-22

The maintainer subsequently authorized updating the existing GitHub repository.
Publication includes the 20 history feature source, test, example and documentation
files. The verified regression result is 569 passed, 0 failed and 0 skipped;
packaged source and resources still match the clean-install-tested wheel.
Local reports, build artifacts, temporary repositories and approval records are
excluded. Dependencies and existing Git history are unchanged.

## Feature 04 — Imported permission observations (2026-12-31)

Implemented `hubgrard usage` in the existing clean trusted checkout. The command
imports local native evidence and compares it with existing declared permissions;
it does not instrument workflows or collect runtime traffic. Work is local: no
source commit, push, publishing, deployment or account change was performed.
No dependencies, lockfile entries, approval records or existing report versions
were changed. Target workflows, comments and imported values are treated as data.

The new `observations` package provides strict versioned JSON validation,
no-follow reads, external digest-bound trust assertions, identity/context/matrix
matching, quarantine, deduplication and highest-level aggregation. The CLI table
and optional scriptless HTML use existing report infrastructure. JSON contains
safe structured metadata, separate rejected/quarantined totals, coverage scenarios,
age, provenance and manual verification guidance. Raw scripts, environments,
headers and arbitrary imported fields are excluded. Observations never enter the
scanner's findings or policy/approval decision functions.

Decisive trade-off: a closed native format and separately selected trust assertions
provide local evidence review without inventing vendor provenance or integrating
recommendations into security decisions. Monitor and Advisor documentation were
inspected; no genuine versioned export fixture meeting the attribution contract
was verified, so no adapter or vendor compatibility is claimed. The mapping guide
preserves the distinction between recommendations and measured operations.

Exact setup and installed CLI demo:

```bash
uv sync --locked --group build --python 3.12
.venv/bin/hubgrard usage examples/observations/repository \
  --repo-id demo/project --commit aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa \
  --import examples/observations/native.json \
  --trust examples/observations/trust.json \
  --as-of 2026-12-31T12:00:00Z --format json
```

Actual simulated output: **4 accepted records, 4 runs, 4 attempts, 1 skipped job**;
`contents` and `packages` retain `observed_write`, with provenance `simulated`, no
rejections/quarantine and exit **0**. Repeating with
`examples/observations/without-release.json` produced **3 accepted records**,
`contents: observed_read`, `packages: no_data`, missing trigger `release`, one
skipped job and exit **0**, with coverage warnings. The simulated commit identity
is not a real checkout assertion. `--as-of` intentionally pins demo age; production
review defaults to current UTC. JSON and HTML outputs were exercised under
`outputs/observations/`, outside the synthetic target, using fresh paths.

Verification commands actually run:

```bash
.venv/bin/python -m pytest -q tests/test_cli.py tests/test_snapshot.py tests/test_exposure.py
.venv/bin/python -m pytest -q tests/test_observations.py
.venv/bin/python -m pytest -q --junitxml=outputs/observations/regression-final.xml
work/review-tools/bin/ruff check --select E4,E7,E9,F,I,UP,B src tests
work/review-tools/bin/ruff format --check src/hubgrard/observations src/hubgrard/reporting/usage.py tests/test_observations.py
work/review-tools/bin/bandit -q -r src -f json -o outputs/observations/bandit.json
.venv/bin/python work/observations/verify_install.py
git diff --check
```

The focused pre-change baseline passed **55 tests**. The two key acceptance tests
first failed because the observation package did not exist. After implementation,
**75 focused tests** passed; two further trailing-newline validation cases were
added during review. The final full regression passed **646 tests, 0 failed,
0 skipped**, including **77 observation tests**. An earlier full run passed 644
before those two additions. Lint initially found two test import-order issues;
they were corrected, and final lint and formatting passed. Bandit reported
**0 unsuppressed findings and 0 errors**; existing suppression-comment warnings
remain in its output. No type checker is configured, and no type-check pass is
claimed. There are no new dependencies and no fresh vulnerability audit is claimed.

Coverage includes wrong repository/commit/job/workflow, absent/self-asserted/stale
trust, future and aged evidence, conflicting fingerprints, mixed attempts,
Cartesian/include/exclude matrices, dynamic/oversized matrices, exact and
conflicting duplicates, inconsistent run metadata, missing and skipped evidence,
recommendation separation, sensitive field sentinels, terminal/HTML escaping,
duplicate JSON keys, invalid scope-specific levels, byte/depth/count bounds,
symlinks, FIFOs, linked/target-local trust, output overwrite/target-write refusal,
and unchanged original scan and policy results. The preservation test confirmed
unchanged target bytes/modes/mtimes. A socket-rejection test ran the actual usage
pipeline without attempted Python network access; no OS-level network trace is
claimed.

Offline wheel and source-distribution builds installed into two new isolated
Python 3.12 environments using cached, hash-pinned dependencies. Both passed all
module imports, command help, both deterministic JSON demos and offline HTML.
Packaged Python/resources matched source and contained both schemas/template;
the sdist included the guide, tests and native synthetic fixtures and excluded
work/output environments. Per installation, **4 legacy scans, 2 comparisons,
1 history and 1 exposure** matched the prior installed package exactly. All
**74 synthetic fixture files** retained bytes, modes and mtimes. Detailed local
results are in `outputs/observations/installation.json`; build cache location
warnings were checked against actual archive contents.

Limits and unsupported cases are documented in [the feature guide](observations.md):
256 KiB/import, 8 imports, 1,000 records, 8 KiB/record, JSON depth 12, bounded static
matrices/scenarios, and the existing safe scanner/output budgets. Dynamic matrices
fail incomplete; vendor adapters, authenticated live provenance and independent
checkout-to-commit proof are not implemented. An external trust assertion is an
operator decision, not proof of measured behavior. Missing context fingerprints
remain visible as unbound evidence. No live workflow, browser visual, non-POSIX or
hostile concurrent filesystem-mutation validation was performed. Automated HTML
escaping/CSP checks passed. No skipped test is counted as passing.

Next steps, only with separate scope: obtain a genuine versioned vendor fixture
for a conservative adapter and independently verified attribution; perform visual
acceptance of the optional HTML view. Rollback needs no migration: stop using
`usage`; the existing scanner/policy/approval commands and stored data are unchanged.

### Observations feature publication — 2026-12-31

The maintainer subsequently authorized updating the existing GitHub repository.
Publication includes 23 feature source, test, synthetic example and documentation
files. Prepublication verification confirmed 646 passed, 0 failed and 0 skipped,
and all 134 packaged source/resource files still matched the tested wheel.
Local reports, build environments and actual approval records are excluded.
The example trust assertions are explicitly simulated. Dependencies and existing
Git history remain unchanged.
