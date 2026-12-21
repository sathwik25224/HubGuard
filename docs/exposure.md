# Potential permission exposure

Hubgrard connects workflow jobs, step instances, declared permissions and potential
resources. This is an offline declaration review. It does not measure token use,
attribute an operation to an action, or establish that GitHub granted access.
Every job explicitly reports **No runtime evidence**. Unobserved operations are
not necessarily impossible.

## Setup and synthetic demo

Use Python 3.12 from the trusted source checkout:

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
hubgrard exposure --help
hubgrard exposure examples/exposure/head --format json
hubgrard exposure examples/exposure/head --format html --output outputs/exposure-demo.html
hubgrard exposure examples/exposure/head --workflow .github/workflows/ci.yml --job read_job
hubgrard compare examples/exposure/base examples/exposure/head --out outputs/exposure-comparison --ci
```

Output paths must be separate from scanned targets. Choose fresh filenames;
existing files are never overwritten. Open the generated HTML locally. Native job
links and disclosure controls work with the keyboard. Open a job before using
browser Find within its evidence table; searching collapsed details varies by
browser. Tables have captions, column headers and a focusable scroll region.

The fixtures use `actions/checkout@v4` in two jobs: `read_job` declares `contents:
read`; `write_job` declares `contents: write` and `id-token: write`. HEAD adds one
synthetic script step to `write_job`. Nothing is executed or fetched. The exposure
command exits **0** with **2 jobs, 3 steps, 3 declared grants, 3 potential resource
nodes and 5 shared step/grant pairs**. BASE has 3 such pairs. Comparison reports
**zero permission increases** and **two UNCHANGED_GRANT_NEW_STEPS** rows. The default
policy independently returns **REVIEW_REQUIRED**, exit **1**, because the additional
script has unsupported static permission requirements.

## Evidence model and compatibility

Standalone exposure JSON uses schema `1.0`. Comparison reports use `3.2`, and
approval-aware reports use `4.2`, containing the same `exposure` model as HTML.
Earlier `3.0`/`3.1` and `4.0`/`4.1` review formats remain accepted. Consumers that
restrict version strings must recognize the new versions. Snapshot serialization,
context fingerprints, approval journals and policy decisions are unchanged.

The typed graph contains workflow, job, shared-context, step, permission, resource
and optional dependency nodes. IDs are deterministic; steps use workflow path,
job ID and position, so repeated action labels remain separate. Each node and edge
has source location (nullable when unavailable), evidence type and uncertainty.
Dependencies require the existing manifest evidence, enabled with
`--track-dependencies`; they are associated with the job, not guessed individual
steps. Step signatures support counting added/replaced declarations without
retaining raw scripts, names, inputs or environment values.

A Day 3 snapshot alone remains usable through `exposure.graph.build(snapshot_dict)`.
It has only partial static evidence, so duplicate evidence at a source location is
grouped and step positions remain unknown. New live snapshots retain a private
in-memory step inventory from the already parsed workflow; it is not added to
persisted snapshot records. Added-step comparisons require complete inventories.
Trade-off: this preserves existing snapshot and approval compatibility while
making historical inventory gaps explicit.

Comparison labels distinguish new potential access, removed/reduced declarations,
unknown transitions and unchanged grants shared with additional/replaced steps.
Unknown wildcard defaults never become asserted reductions. Removed jobs have no
link into the HEAD graph. Incomplete analysis does not emit exposure-change claims.
These labels do not alter policy severity, decisions or enforcement.

## Capability catalog

The packaged version `1.0` catalog covers `contents`, `packages`, `issues`,
`pull-requests`, `deployments` and `id-token`. Levels were checked on 2026-12-21
against the official [permissions syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions)
and [OIDC permissions reference](https://docs.github.com/en/actions/reference/security/oidc#workflow-permissions-for-the-requesting-the-oidc-token).
The installed model also checks catalog levels against the scanner's scope syntax.
Scanning and rendering never consult those websites.

`none` produces no resource edge; unresolved defaults remain unknown. Scopes outside
the six-scope catalog remain visible without invented resource mappings. `write-all`
is explicitly broad, and the diagram is not exhaustive coverage. OIDC `write`
permits requesting an identity token; external trust and cloud access remain
unknown. Declared `none` restrictions are separate from unverified repository,
organization, fork, branch-protection and external-trust constraints.

## Bounds, exits and security

Existing safe YAML and filesystem protections apply, including symlink rejection,
100 workflow files, 256 KiB per file, depth 40 and 20,000 tokens per file. Exposure
allows 100 steps/job, 5,000 steps/scan, 50,000 nodes and 100,000 edges; existing job,
permission and report-output limits still apply. Exceeding analysis bounds fails
closed. No workflow execution, expression evaluation, target imports, installation
of target dependencies or network access occurs.

HTML shows at most 100 jobs, 100 step/permission rows per job and 200 change rows,
with exact omission counts. Filters select a job before presentation truncation.
JSON retains all bounded graph evidence in factored form (steps and grants, rather
than duplicating their full Cartesian product). Summary totals always describe the
same full filtered evidence in both formats. No synthetic risk score is generated.

Exposure exits **0** for complete analysis, including potential access; **2** for
invalid/incomplete input, no workflows, unmatched filters or unsafe output paths.
Exit **1** remains reserved for existing policy-enforcing commands. Hostile labels
are escaped, terminal controls are encoded, and only generated IDs become links.
Reports contain trusted local CSS with a hash-based CSP, no scripts, remote assets
or untrusted SVG/styles. This feature accepts no runtime records: adding verified
runtime ingestion requires a separate design.

## Verification and rollback

```bash
python -m pytest -q
python -m pytest -q tests/test_exposure.py
ruff check --select E4,E7,E9,F,I,UP,B src tests
uv build --no-build-isolation
```

See [progress](progress.md#potential-permission-exposure--2026-12-21) for actual
results, clean-install evidence and browser limitations. Tests check job isolation,
unknown/empty permissions, changed grants, duplicate actions, hostile labels,
graph integrity, native navigation, truncation, deterministic output, output-path
protections and rendering under a network-denying test harness.

To roll back, reinstall the previously verified package from trusted local build
artifacts. No persisted data migration or approval reset is required. Keep prior
reports for audit history; older binaries need not accept new review versions.
Do not remove approval records or rewrite Git history. Future work may add a
versioned persisted step inventory and separately verified runtime evidence;
neither is inferred by this implementation.
