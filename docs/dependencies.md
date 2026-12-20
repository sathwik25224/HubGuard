# Local dependency tracking

Dependency tracking closes a configuration-only review gap: a privileged job can
run the same script with unchanged permissions while an imported helper changes.
Hubgrard records possible local file dependencies, their byte digests and the
paths connecting them to each job. It never runs the workflow or imports target
Python modules. This evidence describes possible execution, not proof of execution
or runtime access.

## Setup and first comparison

Use Python 3.12 from the trusted project root:

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
hubgrard compare examples/deps/base examples/deps/head --track-dependencies --format json
```

The synthetic example returns exit **1**, `REVIEW_REQUIRED`, zero permission
increases and one modified file, `scripts/release_utils.py`. Its explanatory path
is `.github/workflows/release.yml#release → scripts/deploy.py → scripts/release_utils.py`,
affecting declared `contents: write`. No example workflow is executed.

`--track-dependencies` is available on `snapshot`, `verify`, `compare` and `check`.
Comparison without the option retains the previous report and behavior. With the
option, BASE and HEAD use independent providers and budgets. A changed dependency
of a job declaring write access adds a review result; mandatory policy blocks
still take precedence. Audit policies remain non-enforcing.

## Approvals and trusted policy

Use fresh, separate output paths. These commands create a **simulated** baseline
approval in an isolated local store, not an authenticated review:

```bash
hubgrard snapshot examples/deps/base --repo-id demo/dependencies --track-dependencies --out outputs/dependency-baseline.json
hubgrard approve outputs/dependency-baseline.json --target examples/deps/base --workflow .github/workflows/release.yml --job release --reviewer 'Simulated reviewer' --reason 'Synthetic dependency demonstration' --expires-in 1d --approvals outputs/dependency-approvals --confirm
hubgrard compare examples/deps/base examples/deps/head --repo-id demo/dependencies --approvals outputs/dependency-approvals --require-approvals --track-dependencies --format json
hubgrard verify examples/deps/head --repo-id demo/dependencies --approvals outputs/dependency-approvals --track-dependencies --format json
```

The changed helper produces `CONTEXT_CHANGED` and `REVIEW_REQUIRED`. Changing only
an unrelated README preserves `VALID`. Approval creation freshly scans the target
with the snapshot's coverage; a stale snapshot cannot approve changed bytes.
Comparison never rewrites approvals. Observation recording remains a separate,
explicit existing option.

A trusted JSON policy can set the top-level boolean
`"require_dependency_tracking": true`, alongside its existing schema, name, mode
and rules. It automatically enables tracking on compare/check/verify and on
`snapshot --policy FILE`; it also requires sensitive-job approval and an explicit
repository identity for verification. Policy is never discovered from a proposed
change. `approve --policy FILE` also enforces this coverage when rescanning.

Older approvals still load, but their missing dependency component requires a
fresh snapshot and review when tracking is selected or mandatory. Disabling
tracking cannot validate an approval that contains dependency evidence: missing
coverage changes its context. Any unsupported or failed requested dependency
analysis yields `INCOMPLETE` rather than a valid approval.

## Supported relationships

- A single preceding, unconditional `actions/checkout` of the current repository;
  a literal checkout `path`, workflow/job run defaults and step working directory.
- Literal `python`, `python3` or `python3.12` script invocations and simple `-m`
  invocations. Script imports search the script directory; module invocations
  search the working directory. Unambiguous local modules, regular packages,
  package initializers and package-relative imports are inspected with bounded AST
  parsing. Modules absent from the supported local search root are marked external;
  installed packages are neither loaded nor inspected.
- Simple `bash`, `sh`, `source`, `.` and supported shebang script invocations.
  Sourced scripts retain the caller's working directory. Shell expansions,
  operators, assignments, `cd`, loops and compound commands are unresolved.
- Local composite `action.yml`/`action.yaml`, nested local actions, the literal
  `github.action_path` prefix within composites and local reusable workflows.
  Their YAML uses the existing bounded parser and rejects duplicate keys, aliases,
  custom tags, merges and multiple documents. Remote action code is external.
- Explicit Dockerfiles (`docker build -f`, supported build-action `file` inputs,
  or local Docker action metadata), literal setup-python `cache-dependency-path`
  inputs, and `pip install -r/-c` inputs including simple relative requirements
  includes. These files are hashed; package code is not inspected. Dockerfile
  instructions beyond FROM/LABEL/MAINTAINER are explicitly unresolved because
  their build context, execution or file relationships need further analysis.

No directory is treated as executed simply because it exists. Graphs retain all
incoming references, avoid recursive cycles and present one deterministic shortest
explanatory path per changed file/job. `other_shortest_paths` counts alternative
shortest edge paths; longer paths and cyclic walks are not enumerated.

## Bounds and filesystem controls

`FileProvider` exposes relative-path list/stat/read operations independently of the
disk adapter, leaving room for a future Git-blob adapter. The disk adapter anchors
reads to a verified directory descriptor, walks components with `O_NOFOLLOW`, opens
only regular files and checks size before reading. Symlinks, special files,
absolute paths, traversal, `.git` paths and dynamic paths are rejected. Reads check
file identity and metadata for changes, and never write to target trees.

Defaults per independent scan are depth **12**, **500** unique cached files,
**1 MiB** per file and **10 MiB** cumulative bytes, with **2,000** edges and
**10,000** provider operations. Per-job graph states are also capped at 500.
Directory listings stop at 500 entries. Shared file bytes are cached once per scan;
graph work across jobs still consumes the shared edge budget. Python inspection
is capped at 20,000 tokens/AST nodes and lexical bracket depth 40; YAML keeps its
stricter existing 256 KiB, 20,000-token and depth-40 limits. Shell inspection
also caps each line at 64 KiB, the input at 20,000 lines and recognized command
references at 2,000. Limits and failures
produce explicit issue codes, without raw parser text, script bodies or secrets.

Snapshots are not atomic filesystem snapshots. Scan stable, independently prepared
BASE and HEAD trees. Network filesystems and hostile concurrent filesystem
replacement have not been validated on additional platforms.

## Format, exit behavior and limitations

Manifests use schema **1.0**, SHA-256 file-byte digests, sorted root-relative paths,
typed directed edges, source locations, resolution status and fixed issue codes.
The manifest digest binds paths, types, resolution and content; diagnostic source
line changes alone do not change it. Workflow step ordering remains bound by the
existing configuration fingerprint. Tracked contexts use **1.1**, with a distinct
`file_dependencies` component; the existing `dependencies` component still means
job `needs`. The security-snapshot envelope stays **1.0**. Tracked review reports
use **3.1**, or **4.1** with approval monitoring, and add `dependency_review`.
JSON, terminal and escaped HTML reports include affected permissions and paths.
No file bodies, raw commands, input values or absolute target paths are persisted.

Exit **0** means completed/pass (including non-enforcing audit findings), **1**
means an enforced review or block, and **2** means incomplete analysis/error.
Unsupported tracking is conservatively incomplete even when explicitly opted in
without a mandatory policy. Unknown forms cannot silently become a pass.

Byte-level changes, including comments in a dependency, may trigger review.
Custom Python search paths, namespace packages, dynamic import/execution, known
file-generation forms, generated/missing files, competing checkouts, other refs,
conditional checkouts, unsupported shells and ambiguous metadata are unresolved.
This is a small static grammar, not complete Python, shell, Docker or Actions
semantics. Indirect runtime dispatch, arbitrary file reads, behavior of external
packages/actions and arbitrary generated content are not resolved. Digests do not
authenticate reviewers or establish that dependencies are safe.

## Verification and rollback

```bash
pytest -q tests/test_dependencies.py
pytest -q
ruff check --select E4,E7,E9,F,I,UP,B src tests
uv build --no-build-isolation --out-dir dist
```

The dependency suite uses synthetic targets and private temporary stores. It
covers approval invalidation, README stability, shared files/cycles, nested actions,
reusable workflows, package imports, traversal, symlinks/special files, deletion,
dynamic imports, old approvals, checkouts, bounds and CLI exits. The packaged
manifest schema and dependency HTML template must also work in a clean install.

To opt out, omit the flag where trusted policy permits. Keep existing approval
records unchanged. To roll back the implementation, retain a backup of the current
journal and restore the previous application version; earlier binaries cannot
read context 1.1 records. Use an independently preserved pre-feature journal with
an older binary, rather than deleting or rewriting newer records. Re-enable
required coverage and obtain fresh reviews before using the feature again.
