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
