# Standalone security dashboard

Generate a report into a new, explicit location outside both scanned targets:

```bash
hubgrard compare examples/base examples/head --format html --output outputs/day3-review.html
hubgrard compare examples/base examples/head --out outputs/day3-review
hubgrard check examples/secure --format html --output outputs/secure-review.html
```

The broad comparison intentionally exits 1 while still writing its reports.
`--out` creates `review.json`, `review.html` and `summary.txt`. It cannot be combined
with `--format` or `--output`. `--output` uses the selected format (text by default).
Without an output option the selected format goes to stdout. Output failures exit
2 and use fixed, path-free stderr diagnostics. Files are never overwritten; choose
a new destination each time. Parent directories may be created outside targets.

Open the generated HTML directly in a browser. No web server, remote assets,
JavaScript, analytics or installed fonts are required. Native links navigate
sections and `<details>` expand findings/recommendations. Tables scroll within
their containers. The CSS switches to two metric columns and stacked decision
panels at 760px; keyboard focus and a skip link are provided.

The dashboard includes real executive counts, decision reasons, changed/unknown
permissions, structural and execution-context changes, all five finding states,
policy compliance, reductions/resolutions, Day 2 advice and limitations. Expanded
findings show identity, rule, priority, location, evidence, confidence and policy
action. Severity colors always have text labels. Unchanged permission rows are
retained in JSON rather than filling the HTML table.

## Security and reproducibility

Jinja2 autoescaping is always enabled. Only packaged CSS receives trusted markup
handling. Report strings—including policy names and filenames—are escaped;
control/bidi/surrogate characters become visible Unicode escapes. Nothing from
workflow content becomes an attribute URL, script, template or CSS rule.

CSP denies all resources by default, allows only the exact SHA-256 hash of the
embedded stylesheet and disables scripts, connections, forms, objects and base
URLs. No untrusted `href` or external link is emitted. CSP is defense in depth;
autoescaping remains required. Reports contain no raw commands, environment
values, absolute target paths or private context values.

JSON is deterministic and has no timestamps. HTML alone includes a generated UTC
date by default. `--ci` omits that volatile date and labels the report deterministic;
all three CI formats are reproducible. The report is ordinary editable local HTML,
not authenticated approval or tamper-proof evidence.

Output handling uses POSIX directory descriptors, no-follow opens, inode ancestry
checks and exclusive creation. Existing files and symlinks are refused. Bundles
are preflighted, but a disk failure during writing can leave partial new files;
they are retained for inspection and are never silently replaced. Concurrent
hostile directory renames/mount changes are outside the stable-filesystem threat
model. Reports should be stored in a trusted directory.

## Verification status

Automated tests cover report counts, all finding groups, empty/150-job reports,
HTML injection, terminal controls, CSP stylesheet hashes, no remote URLs,
responsive CSS rules, output boundaries and deterministic CI rendering.
Desktop/mobile **visual browser verification remains unfinished**: the local
Chrome sandbox could not initialize and the in-app browser URL policy rejected
`file:` URLs. No sandbox or browser security restriction was bypassed. Open the
generated report at desktop width and about 390px before considering visual
acceptance complete. Printing may omit collapsed details; JSON preserves the full
structured results.

## Approval-aware dashboard

Schema 4.0 adds live-data approval counts, per-job state/reasons, reviewer label,
reason, fingerprint, expiry warnings, declared write capabilities, context change
digests and event/replacement history. Existing findings, policy and recommendation
sections are preserved. Template data is autoescaped; no script or remote resource
is introduced. The demo appends its actual asserted synthetic scenario results.
Automated security checks do not replace the still-pending desktop/mobile visual
review; no verified screenshot is available from this environment.
