# Committed permission history

`hubgrard history` reconstructs declared permission changes from local committed
Git objects. It leaves HEAD, refs, index, worktree and untracked files untouched.
Every result is **retrospective evaluation under today's rules and trusted current
policy**, not a claim about historical policy decisions, runtime grants or author
intent. Nothing in a target repository is executed or imported.

## Setup and demonstration

Use Python 3.12 and a system Git executable. Git 2.53.0 on Linux was tested.

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
hubgrard history --help
hubgrard history /path/to/repository --last 100 --ref HEAD --format json
hubgrard history /path/to/repository --workflow .github/workflows/ci.yml --job build --scope contents
hubgrard history /path/to/repository --format html --output /separate/path/history.html
```

`--last` is an integer from 1 to 1,000, default 100. `--ref` accepts `HEAD`, an exact
branch/tag name, a full `refs/heads/...` or `refs/tags/...` name, or a complete
40-character commit ID. Branch/tag ambiguity is rejected. Annotated tags and
detached HEAD work. Revision expressions such as `HEAD~2`, option-like strings and
pathspecs are unsupported. The ref resolves once; subsequent reads use fixed IDs.
Filters select displayed events and open grants; they never suppress whole-range
policy evaluation or gaps. JSON is the default. Existing output files are never
overwritten and report destinations must be outside the target repository.

Create a **fresh synthetic** fixture under an existing trusted parent:

```bash
mkdir -p work/history outputs/history
python examples/make_history_demo.py --output work/history/demo
hubgrard history work/history/demo --last 100 --ref HEAD --format json --output outputs/history/demo.json
hubgrard history work/history/demo --format html --output outputs/history/demo.html
```

The generator, explicitly separate from the scanner, creates four synthetic
commits: read → write → unchanged → read. It refuses an existing destination.
No fixture workflow runs. This history exits **1** under the default current
policy because the increase requires review. Its three events are a root read
grant, the write increase and the reduction; the middle write commit has **zero
permission changes**. The JSON supplies exact commit IDs and UTC timestamps.
Open the standalone HTML locally; native anchors and disclosure controls expose
each commit's evidence and gap explanation without scripts or remote assets.

For a larger sample:

```bash
python examples/make_history_demo.py --output work/history/sample-100 --commits 100
hubgrard history work/history/sample-100 --last 100 --format json
```

See [recorded verification](progress.md#committed-permission-history--2026-12-22)
for actual timings, introducing/reducing IDs and test totals. These are synthetic
results, not authenticated GitHub execution evidence.

## Traversal, events and uncertainty

The command follows first parents, reversing traversal order for the timeline;
it never sorts by dates. Commit timestamps come from untrusted committer metadata
and can be skewed. Each selected commit is compared to its first parent. One extra
baseline is loaded outside the selected range where available. A verified true
root compares to an empty tree. A shallow boundary or missing parent instead
produces a gap: **present at earliest available snapshot**, with no invented
introduction. A malformed/missing workflow snapshot suppresses change claims on
both sides of the failed comparison. Later known declarations can resume a new
observed interval; they do not establish continuous exposure across the gap.

A merge event describes the difference against its first parent. The original
branch introduction may have happened elsewhere. Workflow/job matching is exact;
renames remain removals/additions. Events cover added, increased, reduced, removed
and unknown permission transitions. Explicit `none` creates no open grant.
Unknown defaults remain unknown. Grant summaries distinguish first observation
in available history from evidence for the current level; first observation may
precede a gap or a later reopening and is not an assertion of continuity.

Schema `1.0` includes resolved ref, baseline/boundary, chronological commit rows,
full IDs, UTC timestamps, first-parent IDs, relative workflow/job/scope, before and
after levels, source location and its commit, evidence, uncertainty, policy
results, gaps, open grants, diagnostics and deterministic cache counts. Commit
messages, authors, raw scripts, environment/input values and absolute target paths
are excluded. JSON preserves all bounded rows. HTML displays the latest 100 commits,
200 events and 100 dependency changes per displayed commit, and 200 open grants;
it reports omitted counts. Summary totals still describe the full filtered JSON.

## Current policy and optional dependencies

The existing comparison engine, permission classifier, policy evaluator and
blocking/review decision precedence are reused. `--policy` selects a packaged
policy or an explicit trusted JSON file outside the target. It is loaded once and
used unchanged throughout; historical policy files are never selected automatically.
The report includes a policy fingerprint. Audit policies remain non-enforcing.

`--track-dependencies` uses a committed-tree adapter for the existing read-only
file interface. It inspects only supported referenced local blobs and reports
changes to digest-only dependency evidence. It never inspects the current copy of
those files, fetches actions, installs packages or initializes submodules. Existing
[dependency syntax and limits](dependencies.md) remain applicable. Unsupported
required analysis yields incomplete results, never a pass.

Historical approval replay is unsupported. Policies containing approval rules or
`require_dependency_tracking` (which currently also mandates approval verification)
are explicitly rejected with exit 2. Use an independently trusted retrospective
policy and opt-in tracking to inspect declarations. The command never uses today's
approval journal as evidence of a past approval and never modifies approval records.

Exit codes aggregate the selected range: **0** for complete/pass or audit concerns,
**1** for any enforced review/block, **2** for gaps, invalid/incomplete analysis or
errors. A range containing no workflows/events exits 2. A validated deletion can
legitimately remove the final workflow; its removal event is retained. Filters do
not turn a failing policy or incomplete scan into success.

## Read-only Git boundary and limits

Git plumbing runs with argument arrays and no shell. Only a system Git executable
from the default system path is used. The reader creates temporary trusted bare
control metadata outside the target, points it at the validated object store and
never loads target/global/system configuration, hooks, attributes, replacement refs
or worktree metadata. It reads required refs through no-follow file descriptors.
Only fixed object IDs reach `rev-parse`, `cat-file` and `ls-tree`; there is no checkout,
clone, fetch, diff, filter or submodule command. Network protocols and lazy fetching
are disabled and process environment is explicitly constructed. This follows the
[Git environment and plumbing controls](https://git-scm.com/docs/git), checked on
2026-12-22. The scanner itself never contacts that website.

Only ordinary SHA-1 repositories with a real `.git` directory are supported.
Bare repositories, linked worktrees, `.git` redirection files, alternates,
metadata/object-store symlinks, special files and SHA-256 repositories are rejected.
Partial clones are not hydrated: missing required objects produce gaps/errors.
Historical symlinks and submodules on required paths are rejected. Unusual safe
UTF-8 filenames are supported; control characters/backslashes in required paths
are conservatively rejected and safely represented in diagnostics. Concurrent
hostile replacement of repository metadata is unverified; scan a stable repository.

Bounds include 1,000 selected commits plus one baseline; 60 seconds elapsed work;
20,000 Git commands; 20,000 object-store metadata entries and depth four; 1 MiB per
Git output/object (64 KiB per commit); 256 MiB cumulative Git stdout; and 500 entries
per required tree directory. Existing YAML bounds remain 100 workflows/snapshot,
256 KiB/file, depth 40 and 20,000 tokens/file. Existing per-snapshot job, permission,
evidence and dependency budgets apply. Timeline events are capped at 20,000 and
serialized commit rows at 32 MiB; final output is capped at 64 MiB. A limit fails
closed instead of claiming omitted analysis passed.

The run-local LRU stores sanitized workflow analysis results, keyed by blob ID,
parser/scanner version, workflow path, policy fingerprint and dependency tree
context. Its serialized-data budget is 32 MiB. Repeated blobs avoid the existing
workflow parse/analysis passes; initial misses still use the existing pipeline.
Counters describe workflow analyses/reuses, not individual low-level YAML parser
calls. Raw workflow bodies exist only transiently during scanning, and private
context values are reduced to equality digests before caching. No persistent cache
or historical worktree is written.

Design trade-off: isolated trusted Git control metadata avoids interpreting target
configuration while reusing maintained Git object decoding, at the cost of rejecting
repository redirections and linked worktrees in this milestone.

## Verification and rollback

```bash
pytest -q tests/test_history.py
pytest -q
ruff check --select E4,E7,E9,F,I,UP,B src tests examples/make_history_demo.py
uv build --no-build-isolation
```

No dependency or lockfile changes are needed. Clean wheel/source installs must
include the history schema and HTML template. Reinstall the previous trusted
package to roll back: existing snapshots, reviews and approval journals are
unchanged and require no migration. Retain generated reports as records. Browser
visual acceptance, non-Linux behavior and hostile concurrent metadata mutation
are not certified by the automated tests. Future work may add explicit Git-blob
support for linked worktrees and authenticated historical approval evidence;
neither is inferred today.
