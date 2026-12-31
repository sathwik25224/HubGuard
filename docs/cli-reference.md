# CLI reference

All commands support `--help`. `hubgrard --version` reports the package version.
Malicious paths/arguments are not echoed in failure messages; JSON is ASCII-escaped.

| Command | Arguments and options |
| --- | --- |
| `scan PATH` | `--format text/json`; complete findings exit 0, incomplete/no workflows 2 |
| `usage PATH` | Required `--repo-id owner/repo --commit COMMIT`; repeated `--import FILE`, external `--trust FILE`, `--as-of UTC`, `--max-age-days N`, `--format text/json/html`, `--output FILE`; advisory only, see [observations](observations.md) |
| `advise PATH` | `--format text/json`, `--patch-preview`, `--no-ai` or `--explain local` |
| `compare BASE HEAD` | `--policy NAME/FILE`, `--mode new_changes/full_repository/audit`, `--format text/json/html`, `--output FILE` or `--out DIR`, `--ci` |
| `check PATH` | Same report/policy options; full-repository mode by default |
| `snapshot PATH` | Required `--repo-id owner/repo --out FILE`; output outside target, never overwrite |
| `snapshot-info FILE` | Validate security snapshot and display safe contexts |
| `approve FILE` | Required `--target PATH --workflow RELATIVE_PATH --job ID --reviewer LABEL --reason TEXT --expires-in 30d`; optional `--approvals DIR --policy NAME/FILE --replace ID --confirm` |
| `approvals list` | `--repo-id ID --approvals DIR`; lifecycle state, expiry and remaining seconds |
| `approvals show ID` | `--repo-id ID --approvals DIR`; original record and replayed lifecycle state |
| `approvals revoke ID` | Required `--reason TEXT`; `--approvals DIR`, optional repeated `--target PATH` adds boundary checks |
| `approvals history` | `--repo-id ID --approvals DIR`; safe bound history events |
| `verify PATH` | Approval-aware full review; supply `--repo-id ID`; same reporting options as check |
| `policy list` | List packaged policies, including `approval` |
| `policy validate FILE` | Validate a trusted policy without scanning workflows |
| `doctor` | `--approvals DIR` checks configuration without reading history; `--check-ai` explicitly probes local Ollama |
| `demo` | Optional `--out DIR`; isolated synthetic cases, no real approval store |
| `ai status` | Explicit local model availability probe; no downloads |

Compare/check/verify additionally support:

- `--repo-id owner/repo`: explicit binding identity (not online authentication).
- `--approvals DIR`: trusted external directory; otherwise environment/default.
- `--require-approvals`: explicitly require approval for write-capable jobs.
- `--record-observations`: explicitly persist deduplicated expiry/drift observations.
- `--warning-days N`: expiry warning interval, 0–3650, default 7.

`verify` defaults to the `approval` policy and requires approvals. `--policy` can
select another explicit trusted policy; other mandatory policy matches still apply.
Monitoring does not imply enforcement on ordinary comparisons. Enabling an approval
policy without repository identity fails incomplete. `--out` cannot be combined
with `--format`; it writes `review.json`, `review.html` and `summary.txt`.

`--ci` omits the HTML generation timestamp. Approval results necessarily depend on
the current UTC time; `evaluated_at`, remaining seconds and expiration outcomes
can change across runs. Given identical snapshots, journal, policy and clock,
assessment and ordering are deterministic. UUIDs are generated only for explicit
recording operations, not read-only comparisons.

Approval preview creates no store/record; `--confirm` records the human-requested
action. The command cannot accept incomplete context, wildcard identities, missing
reasons or unlimited lifetime. Reapproval requires explicit `--replace`, a fresh
snapshot and confirmation. A valid approval is not proof of safe execution.

Policy exit codes: 0 pass/warnings, 1 block/review, 2 incomplete/invalid. Audit mode
turns policy concerns into warnings while retaining failure for invalid analysis.
`demo` exits 0 only after assertions succeed. Snapshot-info exits 2 for an
incomplete snapshot. Operational errors never expose raw parser exception text.

## Local dependency coverage

`snapshot`, `verify`, `compare` and `check` accept `--track-dependencies`.
`snapshot` also accepts `--policy FILE` to honor a trusted policy requiring
dependency coverage. See [dependencies.md](dependencies.md) for exact commands,
coverage rules, context/report versions and exit behavior.

## Potential exposure

```bash
hubgrard exposure PATH --format json
hubgrard exposure PATH --format html --output FILE
hubgrard exposure PATH --workflow .github/workflows/ci.yml --job build
hubgrard exposure PATH --track-dependencies
```

JSON is the default. Outputs use the existing protected writer. Filters are exact
workflow-relative path and job ID matches; no match exits 2. Complete declaration
analysis exits 0, incomplete/error/no-workflows exits 2. Compare HTML includes a
linked exposure section automatically. See [the feature guide](exposure.md).

## Committed history

```bash
hubgrard history PATH --last 100 --ref HEAD --format json
hubgrard history PATH --workflow .github/workflows/ci.yml --job build --scope contents
hubgrard history PATH --track-dependencies --format html --output FILE
```

`--policy` selects current trusted rules, never historical target policy. The
first-parent timeline preserves traversal order and reports missing boundaries.
Exit 0 is complete/pass, 1 is an enforced review/block, 2 is incomplete/error.
See [history](history.md) for ref syntax, filters, output protection and limits.
