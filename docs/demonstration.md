# Isolated demonstration

From an installed Python 3.12 environment:

```bash
hubgrard demo --out outputs/demo-review
```

Choose a new directory. Without `--out`, a separate temporary report directory is
created and retained; its absolute dashboard path is printed. The demo works from
an installed wheel outside the checkout because synthetic workflow bytes ship as
package resources. No workflow is executed and no real approval store is touched,
even if `HUBGRARD_APPROVAL_DIR` points to a real location.

The demo creates temporary synthetic repositories and a temporary external store.
It scans an explicit contents-write release job using checkout and a declared
environment, creates a **SIMULATED DEMO REVIEWER** approval, and evaluates:

1. Comments, flow/block formatting and map ordering only: `VALID`, no permission
   increases or context changes; existing evidence uncertainty remains a warning.
2. One additional synthetic third-party action: zero permission increases,
   `ACTION_ADDED`, `CONTEXT_CHANGED`, `REVIEW_REQUIRED`.
3. `write-all`: detected increases, `PERMISSION_CHANGED`, mandatory `BLOCKED`.
4. A controlled clock at expiry: `EXPIRED`, `REVIEW_REQUIRED`.

The command returns success only when these expectations are asserted. It writes
individual JSON reports, `scenarios.json` and a standalone `review.html` that
includes the actual scenario results and clearly labels the simulated review.
The temporary target repositories/store are then removed; report metadata remains.
Inspect the report as untrusted data using a suitable browser; visual acceptance
in this development environment remains unverified. No screenshot was fabricated.

For individual inspection, `examples/approved`, `examples/cosmetic`,
`examples/modified`, `examples/expired` and the existing `examples/restricted`
contain synthetic workflows. `expired` has the baseline bytes; expiry is a
property of the approval timestamp/clock, not of YAML content.
