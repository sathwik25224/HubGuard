# PrivGuard

PrivGuard reviews **declared GitHub Actions permissions** in local workflow files.
It reports broad declarations, sensitive capabilities to review, and unknown defaults.
It includes jobs with no findings. It does not determine what GitHub grants at runtime.

Day 1 is an installable Python 3.12 CLI with deterministic JSON, bounded YAML parsing,
synthetic fixtures and pytest regression tests. There is no web UI, AI integration,
network dependency at scan time, workflow execution or target modification.

## Setup and run

Run these commands from this trusted project directory on Linux with Python/pip
available. The bootstrap downloads dependencies; scanning subsequently works offline.
The following keeps tooling, downloaded Python and caches inside this project:

```bash
python3 -m pip install --upgrade --no-cache-dir --only-binary=:all: --target work/tooling 'uv==0.13.15'
export UV_CACHE_DIR="$PWD/work/uv-cache"
export UV_PYTHON_INSTALL_DIR="$PWD/work/python"
export UV_PYTHON_BIN_DIR="$PWD/work/python-bin"
export PATH="$PWD/work/tooling/bin:$PATH"
uv python install 3.12
uv sync --locked --python 3.12
source .venv/bin/activate
python --version
pytest -q
privguard scan tests/fixtures/broad --format json
```

If uv and Python 3.12 are already installed, start with `uv sync --locked --python 3.12`
and activate `.venv`. `uv.lock` fixes runtime and test dependency versions and hashes.
Python 3.12 is required (`>=3.12,<3.13`). Runtime parsing uses pure-Python
`ruamel.yaml==0.19.1`; pytest is pinned to `9.2.0`. The optional `build` group locks
the backend and its transitive dependencies as well. For a reproducible local build:

```bash
uv sync --locked --group build --python 3.12
uv build --no-build-isolation --out-dir work/dist
```

Run the test/build tools only in the trusted project. Dependency installation needs
an approved package index; the scanner itself never contacts one.

```bash
privguard scan /path/to/local/repository
privguard scan tests/fixtures/restricted --format json
python -m privguard scan tests/fixtures/inherited --format json
privguard scan tests/fixtures/invalid --format json
```

The last command intentionally exits 2 for a duplicate YAML key. To save a report,
explicitly redirect stdout to a separate, trusted output path, never into the target:

```bash
mkdir -p outputs
privguard scan tests/fixtures/broad --format json > outputs/day1-demo.json
```

The broad demo has two jobs: `build` explicitly replaces workflow `write-all` with
`contents: read` (other configurable scopes become `none`); `release` inherits the
workflow block on line 3 and receives exactly one PG001. The scan exits 0.

| Exit | Meaning |
| --- | --- |
| 0 | Complete review, with or without findings |
| 1 | Reserved for future policy violations; never returned by this milestone |
| 2 | Incomplete/invalid input, invalid CLI arguments, or `no_workflows` |

`no_workflows` is a distinct status, not a successful clean scan. Missing workflow
directories in an existing target have this status; a missing/unsafe target is
`incomplete`. Consumers must check status before interpreting findings or empty lists.

## Permission interpretation

A job's explicit permission block replaces the entire workflow block. `{}` means
`none` for every cataloged configurable scope. Explicit mappings make omitted
configurable scopes `none`. An absent job block inherits the workflow block; if both
are absent, the default is unknown. Null, expressions, sequences and arbitrary
permission values are invalid, not another spelling of absence.

The catalog covers `actions`, `artifact-metadata`, `attestations`, `checks`,
`code-quality`, `contents`, `copilot-requests`, `deployments`, `discussions`,
`id-token`, `issues`, `models`, `packages`, `pages`, `pull-requests`,
`security-events`, `statuses` and `vulnerability-alerts`. Most allow
`read`, `write`, `none`; `id-token` and `copilot-requests` allow only `write`/`none`;
`models` and `vulnerability-alerts` allow only `read`/`none`.

`read-all` expands to `read` where supported and `none` for write-only capabilities.
`write-all` expands to `write` where supported and `read` for read-only scopes. These
are normalized declarations against this catalog, not observations of token grants.
Unknown identifier-shaped scopes remain visible as unsupported and make the scan
incomplete. Invalid scope names are redacted; arbitrary invalid values are never echoed.

| Rule | Severity/category | Meaning |
| --- | --- | --- |
| PG001 | warning / broad_access | Selected block is `write-all`; one finding per affected job |
| PG002 | notice / capability_review | Explicit `contents`, `packages` or `id-token` write; may be legitimate |
| PG003 | notice / unknown_default | Both permission blocks are absent |

PG002 is not generated for the expansion of `write-all`. Other scoped writes are
reported as declarations but are outside Day 1 PG002 coverage. No rule claims a
confirmed exploit. `id-token: write` permits requesting an OIDC token and does not
establish cloud access; cloud trust policies need separate review.

Syntax was checked against [GitHub workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions)
and the [OIDC reference](https://docs.github.com/en/actions/reference/security/oidc#workflow-permissions-for-the-requesting-the-oidc-token)
on 2026-12-15. The `models: read` compatibility entry is also documented in
[GitHub's Models in Actions article](https://blog.github.com/ai-and-ml/generative-ai/automate-your-project-with-github-models-in-actions/).
This is a frozen catalog; it is not fetched or updated during scans.

## Input boundary and unsupported cases

- Read only direct, lowercase `.yml`/`.yaml` entries under `PATH/.github/workflows`,
  ordered by filename. Nested directories and other extensions are not scanned.
- Attempt at most 100 matching entries, including invalid entries. On overflow,
  select the first 100 in stable order, report skipped count and mark incomplete.
- Reject files over 262,144 bytes (256 KiB) before reading; bound reads to one byte
  past that limit to detect growth. Reject nonregular entries, including FIFOs.
- Refuse symlinks in the target's path components, `.github`, `workflows` and files.
  POSIX directory descriptors and `O_NOFOLLOW` protect component traversal; files
  are checked before and after opening and reading. No target write handles are used.
- Use ruamel.yaml's pure-Python safe YAML 1.2 parser. Preflight at most 20,000
  scanner tokens and 40 nested mapping/sequence containers (root counts as one)
  before composing a syntax tree. No YAML object constructors are called.
- Bound report expansion to 1,000 jobs and 20,000 total explicit/normalized
  permission rows across a scan. On overflow, retain prior results, stop analysis
  and report `incomplete`. Job and trigger identifiers are limited to 128 characters;
  at most 64 trigger names are accepted per file. These are local safety limits,
  not claims about GitHub's schema limits.
- Accept UTF-8 (optional BOM). Preserve `on` as a string and one-based source marks.
  Reject duplicate keys anywhere, all explicit tags (including standard tags),
  multiple documents, aliases, merge keys (including quoted `<<`), non-string map
  keys, non-1.2 directives and repeated anchors. An unused unique anchor is allowed.
- Invalid YAML/workflow shape rejects that whole file; other readable files still
  produce results. Unsupported permission blocks retain structured diagnostic data.
- Never print YAML excerpts, comments, `run` commands, environment values, absolute
  target paths or raw parser exceptions. JSON and text escape untrusted filenames,
  control characters, non-ASCII characters and undecodable filename bytes.

Reports and filenames remain untrusted data, including after JSON decoding; render
them as text rather than terminal commands, HTML or executable instructions.
There is no auto-fix, target import, expression evaluation, action fetching,
secret inspection, account access, push or deployment. Installation builds only
this trusted project; pass repositories to `scan`, not to a package installer.

This is not full workflow schema validation. Repository settings, fork restrictions,
actor context, implicit platform access, reusable-workflow permission propagation,
action internals and cloud authorization remain unknown. A trigger name alone never
changes the reported access. Enterprise-version differences are not detected.
Non-POSIX systems fail closed; Linux is the verified platform. A concurrently edited
directory is not an atomic repository snapshot; use a stable local checkout.

See `docs/report-format.md` for schema 1.0 and `docs/progress.md` for actual Day 1
verification, implementation decisions and next steps.

The all-file security review and Rules.md checklist are recorded in the review
appendix of `docs/progress.md`. Version 0.1.1 adds bounded report expansion, audited
dependency updates, locked build dependencies and clearer text diagnostics.
