# Hubgrard

**Local, read-only permission reviews for GitHub Actions.**

Hubgrard helps repository maintainers identify jobs that declare broad access,
review sensitive write capabilities, and trace each declaration to its workflow
file and source line. It scans a local checkout and produces readable text or
structured JSON without executing workflows or contacting GitHub. It compares
BASE and HEAD snapshots, separates new risks from existing debt, evaluates trusted
JSON policies and generates a standalone HTML security dashboard. Static evidence,
least-privilege advice, review-only patch previews and optional local explanations
remain available through the advice command.

**Declared permissions are not runtime grants.** Repository settings, fork
restrictions, actor context and other platform policies can affect actual access.
Every report keeps runtime access explicitly `unknown`.

The Python package and command are both named **`hubgrard`**. The external
[GitHub repository](https://github.com/sathwik25224/HubGuard) keeps its existing
identifier, `HubGuard`.

| Status | Details |
| --- | --- |
| Current version | `0.3.0` — Day 3 comparison, policy enforcement and reporting |
| Runtime | Python `3.12` |
| Verified platform | Linux |
| Scan behavior | Offline, read-only; no GitHub token required |
| Reports | Scan/snapshot schema `1.0`; advice `2.0`; review `3.0` |
| Regression suite | 349 passed, 0 failed, 0 skipped; [verification details](docs/progress.md#day-3--operational-security-integration) |

[Why Hubgrard](#why-hubgrard) · [Quick start](#quick-start) ·
[Compare and enforce](#compare-and-enforce) · [Usage](#usage) · [Example](#example-review) · [Rules](#review-rules) ·
[Permission model](#permission-model) · [Security](#security-and-input-limits) ·
[Development](#development) · [Roadmap](#roadmap)

## Why Hubgrard

Permission declarations can be spread across workflow and job blocks. An explicit
job block replaces the workflow block, and an omitted block may leave access to
repository defaults. Reading a single `permissions:` line rarely explains every
job in a workflow.

Hubgrard answers practical review questions:

- Which permissions or execution contexts changed between BASE and HEAD?
- Which findings are new, resolved, unchanged or unverified?
- Which trusted policies require blocking or human review?

- Which jobs select a broad `write-all` declaration?
- Which jobs explicitly request sensitive write capabilities that need review?
- Where was each permission configured, and did it come from the job or workflow?
- Which jobs rely on defaults that cannot be established from local files?

Clean jobs are included alongside findings. Unsupported input and incomplete scans
are reported explicitly, so missing results cannot be mistaken for a clean review.

## Quick start

Requirements: **Python 3.12**, **uv**, and a Linux environment. Run these commands
from the root of this updated, trusted project checkout; pass other repositories
only as data inputs to `scan`, `advise`, `compare` or `check`.

```bash
uv sync --locked --python 3.12
source .venv/bin/activate

hubgrard scan tests/fixtures/broad --format json
```

The example exits `0` and reports two jobs with one PG001 finding. Installation may
need network access; scanning does not. This installs the package from the source
checkout using `uv.lock`, not from a public package named `hubgrard`.

<details>
<summary>Project-local setup if uv or Python 3.12 is not installed</summary>

Run these commands from the cloned Hubgrard directory with Python/pip available.
They keep tooling, downloaded Python and caches inside the project:

```bash
python3 -m pip install --upgrade --no-cache-dir --only-binary=:all: --target work/tooling 'uv==0.13.15'
export UV_CACHE_DIR="$PWD/work/uv-cache"
export UV_PYTHON_INSTALL_DIR="$PWD/work/python"
export UV_PYTHON_BIN_DIR="$PWD/work/python-bin"
export PATH="$PWD/work/tooling/bin:$PATH"
uv python install 3.12
uv sync --locked --python 3.12
source .venv/bin/activate
```

Bootstrap commands download software; follow your environment's network policy.

</details>

## Compare and enforce

Use independently trusted local BASE and HEAD snapshots:

```bash
hubgrard compare examples/base examples/head
hubgrard compare examples/base examples/head --format json --ci
hubgrard compare examples/base examples/head --policy policies/strict.json
hubgrard compare examples/base examples/head --out outputs/review-001 --ci
hubgrard compare examples/base examples/head --mode audit
hubgrard policy list
hubgrard policy validate policies/default.json
hubgrard check examples/secure --policy strict
hubgrard check examples/secure --format html --output outputs/secure-dashboard.html
```

The base/head demonstration introduces `write-all`: it returns **BLOCKED (exit 1)**
and still generates requested reports. A contents read-to-write change produces
**REVIEW_REQUIRED**. Unchanged debt warns under the default policy; a reduction to
contents read passes. Unknown-to-write requires investigation and is never called
a proven escalation. See [all nine scenarios](examples/README.md).

`--out DIR` creates `review.json`, `review.html` and `summary.txt`; open the HTML
locally. It is incompatible with `--format` and `--output`. Every destination must
be outside the scanned targets and must not exist already. The CLI refuses
symlinks and overwrites. Plain output goes to stdout; `--format json` remains
machine-readable. `--ci` omits the HTML generation date for deterministic results.
Comparison and checking always disable AI and never need network access.

| Command | Purpose |
| --- | --- |
| `scan PATH [--format text/json]` | Original declared-permission review |
| `advise PATH [--no-ai] [--patch-preview]` | Evidence and review-only remediation |
| `compare BASE HEAD` | Differential review; default policy uses new changes |
| `check PATH` | Single-repository review; defaults to full policy evaluation |
| `policy validate FILE` / `policy list` | Validate trusted JSON / list packaged policies |
| `ai status` | Inspect the optional local explanation provider |

For `compare`/`check`, exit **0** means PASS/PASS_WITH_WARNINGS, **1** means
BLOCKED/REVIEW_REQUIRED and **2** means INCOMPLETE or an operational failure.
Audit mode preserves policy matches but complete audits exit 0. Incomplete analysis
always exits 2. Empty snapshots remain explicitly `no_workflows`; zero-job review
success is not proof that workflows were examined. `scan`/`advise` still exit 2
when no workflows are found.

```text
BASE + HEAD → existing secure scanner + offline evidence → normalized snapshots
            → permission / finding / context comparison → trusted policy
            → severity + deterministic decision → terminal / JSON / HTML
```

Policies are loaded only by explicit selection or from packaged defaults, never
from HEAD automatically. Use `default`, `strict`, `development`, or a trusted
external file. Full JSON review schema `3.0` includes both normalized snapshots,
all scope rows, stable finding identities, policy results, recommendations and
limitations. Severity, evidence confidence, policy action and decision stay separate.

Read the [comparison design](docs/comparison-engine.md),
[policy reference](docs/policy-engine.md), [dashboard guide](docs/dashboard.md),
[non-executing CI example](docs/ci-integration.md) and [threat model](docs/threat-model.md).

## Usage

Scan an existing local repository:

```bash
hubgrard scan /path/to/repository
hubgrard scan /path/to/repository --format json
python -m hubgrard scan /path/to/repository --format json
hubgrard --help
hubgrard --version
```

Only direct, lowercase `.yml` and `.yaml` files under
`/path/to/repository/.github/workflows/` are reviewed, in filename order. Nested
workflow directories and other extensions are not scanned.

Save a report to a separate, trusted output directory:

```bash
mkdir -p outputs
hubgrard scan tests/fixtures/broad --format json > outputs/permission-report.json
```

Keep saved reports outside the scanned repository. The scanner writes reports to
stdout and does not create or modify target files.

| Exit code | Meaning |
| --- | --- |
| `0` | Complete scan, with or without findings |
| `1` | Not used by `scan`/`advise`; `compare`/`check` use it for BLOCKED or REVIEW_REQUIRED |
| `2` | Invalid input or arguments, incomplete scan, or no workflows |

`no_workflows` is a distinct report status, not a successful clean scan. Missing
workflow directories in an existing target produce `no_workflows`; a missing or
unsafe target produces `incomplete`. Check `scan_status` before using findings.

## Example review

The [broad fixture](tests/fixtures/broad/.github/workflows/ci.yml) declares
`permissions: write-all` at workflow level. Its `build` job overrides that block
with `contents: read`, while `release` inherits it.

```bash
hubgrard scan tests/fixtures/broad --format json
```

| Job | Selected declaration | Source | Result |
| --- | --- | --- | --- |
| `build` | `contents: read`; other configurable scopes `none` | Job block, lines 7–8 | No findings |
| `release` | `write-all` | Workflow block, line 3 | PG001: broad access needs review |

Excerpt from the actual JSON report:

```json
{
  "schema_version": "1.0",
  "scanner_version": "0.3.0",
  "scan_status": "complete",
  "runtime_access": "unknown",
  "summary": {
    "diagnostics": 0,
    "findings": 1,
    "jobs": 2
  }
}
```

The full report includes relative file paths, job IDs, trigger names, explicit and
normalized permissions, source locations, findings, diagnostics and limitations.
It includes the clean `build` job. See the [report format](docs/report-format.md)
for field definitions and comparison guidance.

## Review rules

| Rule | Severity | Meaning |
| --- | --- | --- |
| **PG001** | Warning | Job selects `write-all`; review whether narrower scopes suffice |
| **PG002** | Notice | Explicit `contents`, `packages` or `id-token` write; review whether the capability is needed |
| **PG003** | Notice | Neither job nor workflow declares permissions; the configured default is unknown |

PG001 is emitted once per affected job. PG002 does not repeat the expanded scopes
of `write-all`. An explicit sensitive capability can be legitimate; a finding is
not a confirmed exploit. Other scoped writes remain visible in the report but are
outside the current PG002 rule coverage.

`id-token: write` permits requesting an OIDC token. It does **not** establish cloud
access; the cloud provider's trust policy needs a separate review.

## Permission model

| Declaration | Interpretation |
| --- | --- |
| Job block present | Replaces the entire workflow block |
| Job block absent | Inherits the workflow block, if present |
| Both blocks absent | Unknown default; PG003 |
| `{}` | `none` for all cataloged configurable scopes |
| Scoped mapping | Listed levels apply; omitted configurable scopes become `none` |
| `read-all` | `read` where supported, `none` for write-only capabilities |
| `write-all` | `write` where supported, `read` for read-only scopes |

Nulls, expressions, sequences and arbitrary permission values are invalid. An
invalid explicit job block remains invalid rather than falling back to its parent.
Unknown identifier-shaped scopes stay visible as unsupported and make the scan
incomplete; malformed scope names are redacted and arbitrary values are not echoed.

The scope catalog includes `actions`, `artifact-metadata`, `attestations`, `checks`,
`code-quality`, `contents`, `copilot-requests`, `deployments`, `discussions`,
`id-token`, `issues`, `models`, `packages`, `pages`, `pull-requests`,
`security-events`, `statuses` and `vulnerability-alerts`.

Most scopes accept `read`, `write` and `none`. `id-token` and `copilot-requests`
accept only `write`/`none`; `models` and `vulnerability-alerts` accept only
`read`/`none`. Shorthand expansion describes declarations against this catalog,
not observed token grants. Trigger names alone never change the access assessment.

The catalog was checked on 2026-12-15 against
[GitHub workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions)
and the [OIDC reference](https://docs.github.com/en/actions/reference/security/oidc#workflow-permissions-for-the-requesting-the-oidc-token).
The `models: read` compatibility entry is also documented in
[GitHub's Models in Actions article](https://blog.github.com/ai-and-ml/generative-ai/automate-your-project-with-github-models-in-actions/).
Catalog updates are explicit code changes; scans never fetch external definitions.

## Security and input limits

Workflow contents, comments, filenames and reports are treated as untrusted data.
The scanner does not execute workflows, import target code, evaluate expressions,
fetch actions, inspect secrets, access accounts or modify repositories.

The parser uses pure-Python safe YAML 1.2 and preserves the `on` key and one-based
source locations. Byte, token and container-depth checks run before syntax-tree
composition. No YAML object constructors are called.

| Limit | Behavior |
| --- | --- |
| 100 workflow entries | Attempt the first 100 in filename order; mark overflow incomplete |
| 256 KiB per file | Reject oversized files; reads are bounded to detect growth |
| 20,000 tokens per file | Reject before tree composition |
| 40 nested containers | Reject before tree composition; root counts as one |
| 128 characters per job/trigger identifier | Reject that workflow if exceeded |
| 64 trigger names per file | Reject that workflow if exceeded |
| 1,000 jobs and 20,000 permission rows per scan | Retain prior results, stop analysis and mark incomplete |

Permission-row limits include explicit declarations and normalized rows. These are
local safety limits, not claims about GitHub's schema limits.

Symlinks are refused in target path components, workflow directories and workflow
files. Nonregular entries, including FIFOs, are rejected. POSIX directory
file descriptors, no-follow opens and change checks protect file traversal.

Unsupported YAML includes duplicate keys, repeated anchors, aliases, merge keys
(including quoted `<<`), all explicit tags, multiple documents, non-string mapping
keys, non-UTF-8 input and non-1.2 directives. These restrictions also apply to
otherwise ignored workflow sections. A unique unused anchor is allowed.

Diagnostics use fixed messages without source excerpts or raw parser/OS errors.
Reports omit raw commands, environment values and absolute target paths. Untrusted
strings are ASCII-escaped in both text and JSON. Consumers must escape decoded
strings again for their own display context.

### Current limitations

- This is a permission reviewer, not a full GitHub Actions schema validator or a
  guarantee that a workflow is safe.
- Repository/organization settings, actor context, fork restrictions, implicit
  platform access and GitHub Enterprise version differences are not inspected.
- Reusable-workflow permission propagation, action behavior, expressions and cloud
  authorization are not resolved.
- Linux is verified. Non-POSIX systems fail closed; other POSIX platforms are
  unverified.
- A concurrently edited directory is not an atomic snapshot. Directory enumeration
  duration is not separately bounded, and hostile/network filesystems are unverified.
- Reports are editable local artifacts, not authenticated approvals or tamper-proof
  evidence. Automatic remediation and persistent approvals are not implemented.
- Desktop/mobile visual acceptance remains unverified because browser sandbox/URL
  restrictions blocked local preview; automated dashboard security tests pass.

## Development

### Updating an existing checkout

After applying the rename, run `uv sync --locked --python 3.12` and reactivate
`.venv`. Use `hubgrard` for the executable and `python -m hubgrard` for module
execution; update scripts and Python imports to the new package name. The former
package and executable names are not retained as aliases. For separately managed
installations, install the renamed distribution in a new environment.

Scan JSON schema `1.0`, rule IDs and fields are unchanged; scanner version is
now `0.3.0`. Advice retains schema `2.0`; review output uses `3.0`. Compare reports only under compatible
scanner/catalog versions. Optional local AI configuration uses the `HUBGRARD_AI_*`
environment variables; no persisted settings or credentials are migrated. Historical local artifacts and verification records keep their original
names and contents.

### Tests and builds

Run checks from this trusted checkout with the virtual environment activated:

```bash
pytest -q
hubgrard scan tests/fixtures/broad --format json
hubgrard scan tests/fixtures/restricted --format json
hubgrard scan tests/fixtures/inherited --format json
hubgrard scan tests/fixtures/invalid --format json
```

The invalid fixture intentionally exits `2`. Fixtures are synthetic and are never
executed. The regression suite covers permission replacement/inheritance, unknown
defaults, YAML restrictions, source lines, filesystem boundaries, resource limits,
deterministic output, terminal escaping and read-only/offline scan behavior.

Runtime parsing uses `ruamel.yaml==0.19.1`, templates use `Jinja2==3.1.6`,
and strict JSON contracts use `jsonschema==4.26.0`; tests use `pytest==9.2.0`. Versions and
artifact hashes are fixed in `uv.lock`. The optional `build` dependency group also
locks the build backend and its dependencies:

```bash
uv sync --locked --group build --python 3.12
uv build --no-build-isolation --out-dir work/dist
```

After the dependencies are cached, these commands also support `--offline`.
The wheel has been installed and exercised in a separate environment, outside the
source directory. Actual test counts, release verification and remaining manual checks are recorded
in [progress notes](docs/progress.md).

### Project structure

| Path | Purpose |
| --- | --- |
| `src/hubgrard/cli.py` | CLI, scan orchestration and report rendering |
| `src/hubgrard/discovery.py` | Bounded, read-only workflow discovery |
| `src/hubgrard/parser.py` | YAML preflight, syntax tree and source locations |
| `src/hubgrard/permissions.py` | Scope validation and declaration precedence |
| `src/hubgrard/rules.py` | PG001–PG003 review rules |
| `src/hubgrard/models.py` | Structured report types and limitations |
| `src/hubgrard/comparison/` | Normalized snapshots, permission/finding/context differences |
| `src/hubgrard/policy/`, `risk/` | Trusted policy evaluation, severity and deterministic decisions |
| `src/hubgrard/reporting/`, `dashboard/` | Text, JSON, secure output handling and standalone HTML |
| `src/hubgrard/data/`, `policies/` | Packaged catalogs, schemas and predefined policy examples |
| `tests/`, `examples/` | Regression/security tests and synthetic repository scenarios |
| `docs/` | Report schema, implementation history and review checklist |
| `pyproject.toml`, `uv.lock` | Package configuration and locked dependencies |

When contributing, keep scan-time behavior offline and read-only, add synthetic
regressions for behavior changes, and update the report documentation if semantics
change. Generated environments, caches, build artifacts and local review evidence
under `work/` and `outputs/` are excluded from Git.

## Day 2 advice

```bash
hubgrard advise . --no-ai
hubgrard advise tests/fixtures/checkout_only --format json --no-ai
hubgrard advise tests/fixtures/checkout_only --patch-preview --no-ai
hubgrard advise tests/fixtures/checkout_only --explain local --patch-preview
hubgrard advise --help
hubgrard ai status
```

The default analysis is offline. `--no-ai` explicitly overrides AI environment
configuration. Optional explanation failure falls back to deterministic text and
does not invalidate a successful analysis. `ai status` returns 2 when the provider
or configured model is unavailable; it never installs or downloads anything.

The engine extracts per-job action/version references, step types, shell presence,
reusable references, conditions, deployment-environment presence and token-reference
booleans. It infers multiple operation categories and compares documented candidate
permissions against selected declarations. Unknown scripts/actions/inputs remain
manual review; absence of observed use never proves that a scope is unnecessary.
Severity and remediation confidence are independent.

A high-confidence default checkout-only job may receive a narrower job-level
`contents: read` preview. Every proposal is reparsed and checked for unchanged
unrelated configuration, sibling permissions and no scope increases. Previews use
zero context and placeholder filenames to avoid exposing surrounding source. They
are review aids, never applied automatically.

Example from the checkout-only fixture:

```text
HUBGRARD — GitHub Actions Permission Intelligence
Analysis: complete; runtime access: unknown.
Findings: 1; manual reviews: 0; patch previews: 1
```

All proposed edits still need human validation, even when the manual-review flag is
false. Shell operations, reusable workflows and custom authentication lower
confidence and receive written recommendations only.

### Supported action catalog

Catalog `1.0` supports exact references `actions/checkout@v4`,
`actions/setup-python@v5`, `actions/setup-node@v4`, `actions/upload-artifact@v4` and
`actions/download-artifact@v4` under narrow, documented input conditions. Other
versions and actions remain unsupported until verified; tags are not integrity
pins. Artifact service operations do not automatically imply a GITHUB_TOKEN scope.
See [catalog sources and conditions](docs/remediation.md#catalog-10).

### Optional Ollama setup

Install Ollama separately using its [official distribution](https://ollama.com/download)
and provision a trusted local `qwen2.5:3b` model yourself. Hubgrard does neither.
For a separately managed local service, disable cloud functionality and bind it
to loopback using the [official local configuration](https://docs.ollama.com/faq):

```bash
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

In a separate trusted shell:

```bash
export HUBGRARD_AI_ENABLED=true
export HUBGRARD_AI_PROVIDER=ollama
export HUBGRARD_AI_MODEL=qwen2.5:3b
export HUBGRARD_AI_TIMEOUT=30
export HUBGRARD_AI_MAX_RESPONSE_BYTES=16384
hubgrard ai status
hubgrard advise tests/fixtures/checkout_only --explain local
```

`.env.example` is documentation, not an automatically loaded file. Only a fixed
loopback endpoint is used. Never place a cloud-forwarding service on this port.
Model requests contain predefined evidence only, not workflow source or names.
The model selects explanation IDs; Hubgrard rejects free-form commands/instructions
and renders trusted sentences labeled advisory. It cannot change findings,
confidence, recommendations or patches. All core features work without Ollama.
Live generation has not been verified in this development environment.

### Troubleshooting

- No workflows: provide a repository with direct `.github/workflows/*.yml` or
  `*.yaml` files. A missing target is an input error.
- Incomplete analysis: inspect diagnostics for YAML, discovery or resource limits;
  do not treat omitted results as clean.
- No patch: unknown operations/defaults, custom inputs, conditions, nonstandard
  layouts or comments within the replacement block can make a preview unsafe.
- AI fallback: check local service/model availability and environment values.
  Failed/oversized/invalid responses are discarded without exposing their contents.
- Unrecognized version: the action catalog is intentionally narrow; manual review
  is preferable to guessing permission requirements.

Read [AI architecture](docs/ai-architecture.md), [remediation methodology](docs/remediation.md),
[security boundaries](docs/security.md) and [advice JSON format](docs/report-format.md#day-2-advice-schema-20).

## Roadmap

Day 3 provides local comparisons, policy gates and reporting. Day 4 can build
context-bound approval records on the separated snapshot, comparison and decision
interfaces. Persisted approvals, cryptographic context binding, expiry, invalidation,
GitHub authentication, hosted infrastructure and automatic remediation remain out
of scope. No generated report establishes approval today.

## License

A project license has not yet been specified in this repository.
