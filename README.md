# Hubgrard

**Review GitHub Actions permissions—and the context in which they will be used.**

Hubgrard is a local-first GitHub Actions security auditing tool that analyzes
workflow permissions, detects privilege changes, recommends least-privilege
configurations and identifies when previously reviewed permissions require
another security review.

A job can keep `contents: write` while adding a third-party action, changing its
script or moving to a different environment. Reviewing permission differences
alone misses that change. Hubgrard binds explicit local approvals to versioned
workflow context fingerprints and reports when those approvals no longer apply.

**Declared permissions are not runtime grants.** GitHub settings, fork rules,
actor context and external trust affect runtime access, which remains `unknown`
in reports. An `id-token: write` declaration permits requesting an OIDC token;
it does not establish cloud access.

| Project status | Details |
| --- | --- |
| Version | `1.0.0rc1` — local MVP release candidate; no packaged release published |
| Runtime | Python 3.12; Linux/POSIX filesystem protections |
| Default operation | Offline, read-only analysis; no GitHub credentials |
| Reports | Scan/snapshot `1.0`, advice `2.0`, review `3.2` / `4.2` with exposure; standalone exposure/history/usage `1.0` |
| Release evidence | [Progress and verification](docs/progress.md#day-4--context-bound-approvals-and-release-preparation) |
| License | No license selected; owner decision required before an open-source release |

The Python package and command are `hubgrard`. The existing external
[GitHub repository](https://github.com/sathwik25224/HubGuard) retains its identifier
`HubGuard`; repository identifiers are not branding substitutions.

## Local dependency tracking

Opt in with `hubgrard compare BASE HEAD --track-dependencies --format json` to
connect changed local scripts and imported helpers to affected job permissions.
Snapshots and approvals can bind this evidence; a trusted policy can require it.
See [dependency tracking](docs/dependencies.md) for supported syntax, the synthetic
demo, limits and approval migration.

## Potential permission exposure

Use `hubgrard exposure PATH --format html --output FILE` to explore which steps
share each job's declared access. The offline view separates potential resources
from runtime evidence and explains OIDC limitations. Comparison reports also show
when added steps share unchanged grants. See the [exposure guide](docs/exposure.md)
for the synthetic demo, filters, JSON format, bounds and compatibility.

## Committed permission history

Use `hubgrard history PATH --last 100 --ref HEAD --format json` to find the commits
that added, increased or removed declared access. The offline first-parent timeline
uses committed objects, preserves the working copy and labels shallow or failed
comparisons as gaps. It evaluates history under today's trusted rules. See the
[history guide](docs/history.md) for HTML output, filters and the synthetic demo.

## Imported runtime observations

Use `hubgrard usage PATH --repo-id owner/repo --commit COMMIT --import FILE
--format json` to compare local evidence with declared permissions. Explicit
external trust assertions are required before imported records contribute to
observed levels. Reports distinguish measured operations from recommendations,
retain observed writes, and show skipped jobs, missing scenarios and unknown use.
Imports never change scan findings, approvals or policy decisions. See the
[observations guide](docs/observations.md) for the native format, trust configuration,
CLI table, offline HTML and reproducible synthetic demo.

## Capabilities

- Discover direct `.yml`/`.yaml` workflows in stable order, with bounded YAML 1.2
  parsing, duplicate-key rejection and filesystem protections.
- Explain permission inheritance and job overrides; distinguish broad grants,
  sensitive capabilities, empty declarations and unknown defaults.
- Infer supported permission needs from static evidence, report uncertainty and
  generate review-only patch previews without editing targets.
- Compare repository states, separate new findings from existing debt and apply
  independently trusted JSON policies with CI exit codes.
- Fingerprint typed, normalized workflow context while withholding raw scripts,
  environment values, sensitive inputs and expressions from snapshots/approvals.
- Create explicit expiring approvals; verify, revoke and replace them while
  retaining local history. Detect context changes even without new permissions.
- Produce standalone, escaped HTML dashboards with no scripts or external assets.
- Optionally request constrained explanations from a local Ollama provider.
  AI is disabled by default and cannot influence policy or approvals.

## Installation

From this trusted source checkout:

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
hubgrard --version
hubgrard doctor
```

Alternatively, create a Python 3.12 environment and install the local project:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

There is no published PyPI release in this milestone. The lockfile pins runtime,
test and build dependencies; see [installation](docs/installation.md) for clean
wheel installation and offline operation.

## Quick start

```bash
hubgrard scan tests/fixtures/broad --format json
hubgrard advise tests/fixtures/checkout_only --no-ai --patch-preview
hubgrard compare examples/base examples/head --format json --ci
hubgrard check examples/secure --policy strict
hubgrard demo --out outputs/demo-review
```

The broad comparison intentionally exits **1**. The demo exits **0** only when all
its synthetic scenario assertions pass. It creates a separate temporary approval
store, never executes a workflow, and prints the dashboard's absolute location.
Choose a new output directory for each run: existing files are never overwritten.

The demo demonstrates:

| Scenario | Approval state | Policy outcome |
| --- | --- | --- |
| Comments/formatting only | `VALID` | `PASS_WITH_WARNINGS` from existing static uncertainty |
| Additional synthetic action, same permissions | `CONTEXT_CHANGED` | `REVIEW_REQUIRED` |
| Broaden permissions to `write-all` | `PERMISSION_CHANGED` | `BLOCKED` |
| Reach approval expiration | `EXPIRED` | `REVIEW_REQUIRED` |

These approvals are explicitly simulated. No real approval is created by the demo.

## Architecture

```mermaid
flowchart LR
    W[Untrusted local workflows] --> D[Bounded discovery and YAML parser]
    D --> P[Declared permission analysis]
    D --> C[Typed context canonicalization]
    P --> A[Offline evidence and advice]
    C --> F[Versioned component fingerprints]
    P --> S[Validated snapshots]
    F --> S
    S --> X[Comparison and context drift]
    T[Trusted external approval journal] --> V[Expiry and validity checks]
    S --> V
    X --> E[Policy engine]
    V --> E
    J[Explicit trusted JSON policy] --> E
    E --> R[JSON / terminal / HTML reports]
```

Discovery is shared within an operation. New security contexts extend the existing
snapshot pipeline; they do not replace permission analysis or the policy engine.
[Architecture details](docs/architecture.md) describe boundaries and resource limits.

## Permission review

For a workflow declaring `write-all`, a job with its own
`permissions: {contents: read}` replaces that workflow declaration. A sibling
without an override inherits the broad declaration. Explicit mappings set omitted
configurable scopes to `none`; missing both blocks leaves defaults unknown.

- **PG001:** broad `write-all` declaration.
- **PG002:** explicit sensitive writes needing review, including `contents`,
  `packages` and `id-token`. A legitimate capability is not an exploit finding.
- **PG003:** unknown defaults without an explicit declaration.

Expanded `write-all` scopes do not generate duplicate PG002 findings. Reports
include clean jobs, relative file/job identities, source lines, trigger names,
permission sources and limitations.

## Approval lifecycle

Use a reviewer-controlled directory **outside every scanned repository**. The
default is `~/.local/share/hubgrard/approvals`; `HUBGRARD_APPROVAL_DIR` or explicit
`--approvals DIR` can override it. Existing store directories must have mode `0700`
and journal files mode `0600`.

```bash
hubgrard snapshot examples/approved --repo-id demo/project --out outputs/baseline.json
hubgrard snapshot-info outputs/baseline.json

# Preview the selected job; no record is written.
hubgrard approve outputs/baseline.json --target examples/approved \
  --workflow .github/workflows/release.yml --job release \
  --reviewer maintainer --reason 'Reviewed release publishing capability' \
  --expires-in 30d --approvals /trusted/external/approvals
```

After reviewing the preview, repeat the approval command with **`--confirm`**.
`--target` is required to re-scan and verify the selected context and establish a
safe store boundary. Snapshot metadata alone cannot authorize an approval.
Repository identity is an explicit operator assertion, not a verified GitHub identity.

```bash
hubgrard verify examples/approved --repo-id demo/project \
  --approvals /trusted/external/approvals --format json
hubgrard compare examples/approved examples/modified --repo-id demo/project \
  --approvals /trusted/external/approvals --policy approval --out outputs/context-review
hubgrard approvals list --repo-id demo/project --approvals /trusted/external/approvals
hubgrard approvals show APPROVAL_ID --approvals /trusted/external/approvals
hubgrard approvals history --approvals /trusted/external/approvals
hubgrard approvals revoke APPROVAL_ID --reason 'Review withdrawn' \
  --approvals /trusted/external/approvals
```

Reapproval requires a **new snapshot**, review of differences, and
`approve ... --replace APPROVAL_ID --confirm`. A new UUID is created; the predecessor
and replacement event are retained. Expiry is inclusive: `now >= expires_at`.
Use `--warning-days 7` for the warning window. Comparison and verification are
read-only unless `--record-observations` is explicitly supplied.

Fingerprints and unsigned records are **not authentication**. A reviewer label is
not a verified identity, and someone controlling the approval store can alter its
history. Read the [approval model](docs/approval-model.md) before relying on it.

## Policies and CI

Built-in policies are `default`, `strict`, `development` and `approval`.
`policies/approval.json` blocks `write-all` and requires review for missing,
expired, revoked or changed approvals. Existing rule fields `name` and `severity`
remain required. Policies are explicitly selected; HEAD cannot discover or select
its own policy during comparison.

```bash
hubgrard policy list
hubgrard policy validate policies/approval.json
hubgrard compare /trusted/base /untrusted/head --repo-id owner/project \
  --approvals /trusted/approvals --policy /trusted/policy.json \
  --out /separate/reports --ci
```

Approval monitoring alone (`--repo-id`/`--approvals`) does not add enforcement.
Use an approval policy, `--require-approvals`, or `verify` to require approvals.
A valid approval never suppresses a current mandatory block. Priority is
`INCOMPLETE > BLOCKED > REVIEW_REQUIRED > PASS_WITH_WARNINGS > PASS`.
Audit mode reports concerns without enforcing policy, but incomplete analysis
still exits 2. [CI integration](docs/ci-integration.md) explains trusted checkout use.

| Exit | Scan / advice | Compare / check / verify |
| --- | --- | --- |
| 0 | Complete, including findings | Pass or warning |
| 1 | Reserved | Block or required review |
| 2 | Incomplete, invalid, or no workflows | Incomplete or invalid |

A completely analyzed empty repository is permitted in comparisons so removed jobs
can be identified. It is not equivalent to a clean `scan` result.

## Commands

| Command | Purpose |
| --- | --- |
| `scan PATH` | Declared permission findings |
| `advise PATH --no-ai --patch-preview` | Evidence and review-only remediation |
| `compare BASE HEAD` / `check PATH` | Trusted policy review and reports |
| `snapshot PATH --repo-id ID --out FILE` | Portable, validated security snapshot |
| `snapshot-info FILE` | Inspect snapshot context metadata |
| `approve FILE --target PATH ... [--confirm]` | Preview or explicitly record approval |
| `approvals list/show/revoke/history` | Local lifecycle inspection and revocation |
| `verify PATH --repo-id ID` | Enforce approval policy against current context |
| `policy list/validate` | Inspect or validate policy |
| `doctor [--check-ai]` | Package, schema, rendering and configuration checks |
| `demo [--out DIR]` | Isolated synthetic lifecycle demonstration |
| `ai status` | Explicit local provider availability check |

Use `--help` for exact arguments; see the [CLI reference](docs/cli-reference.md).

## Optional explanations

`hubgrard advise PATH --explain local` explicitly enables the existing local Ollama
adapter. `--no-ai` disables it. Provider failures fall back to offline explanations;
models cannot create, renew or validate approvals. Requests contain constrained
classifications rather than raw workflows. Model installation and live generation
are not part of release verification. See [AI architecture](docs/ai-architecture.md).

## Security boundaries and limitations

The trusted scanner, selected policy, local clock and external approval directory
must be controlled independently from proposed workflow changes. All workflow
text, filenames and generated reports remain untrusted. Hubgrard never imports
code from a target, executes workflows, resolves secrets, fetches actions or writes
remediation into scanned repositories. Reports escape hostile values and withhold
raw scripts/environment/input values. Reviewer-entered reasons are retained; do
not paste credentials into labels or reasons.

Static analysis cannot establish runtime grants, external action behavior, changes
behind mutable tags or cloud trust. Referenced local file changes are covered only
when dependency tracking is enabled and the reference form is supported.
Expressions are fingerprinted literally, not evaluated. Unknown context fields,
unknown defaults and unsupported shapes cannot be approved. Dependency contexts
are conservative and can require extra review. Digests are not encryption or
proof of provenance. Storage supports local Linux/POSIX semantics; other platforms
and hostile/network filesystems are unverified.

Automated dashboard escaping/CSP tests run; desktop/mobile visual inspection is
still unverified because the available browser environment could not safely open
local artifacts. No screenshot is presented as verified. Live optional Ollama
generation also remains unverified. [Threat model](docs/threat-model.md),
[security limitations](docs/security-limitations.md) and [SECURITY.md](SECURITY.md)
explain the remaining boundaries.

## Development and release review

```bash
uv sync --locked --group build --python 3.12
uv run --locked pytest -q
uv run --locked coverage run --branch --source=src/hubgrard -m pytest -q
uv run --locked coverage report
uv build --no-build-isolation --out-dir dist
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for review requirements and
[CHANGELOG.md](CHANGELOG.md) for the four milestones. The release candidate is
prepared locally for owner review; no push, release, deployment or PyPI upload is
performed by development commands.

Future work includes authenticated reviewer identities, signed records, protected
centralized storage, trusted CI/GitHub App integration, repository-script tracking
and external dependency resolution. These are not current capabilities.

No project license has been selected. Dependency licenses do not license this
project; the owner must choose terms before calling it an open-source release.
