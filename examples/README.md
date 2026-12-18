# Synthetic review scenarios

These repositories are data fixtures. Never run their workflows. Only direct
`.github/workflows/` files are scanned. Nothing here enables this project's CI.

```bash
hubgrard compare examples/base examples/head --format json --ci
hubgrard compare examples/base examples/head --out outputs/demo-review --ci
hubgrard check examples/secure --policy strict
hubgrard check examples/restricted
```

`base` declares contents read; `head` introduces write-all. `secure` is a checkout
job with explicit contents read. `restricted` uses an empty permission block with
an artifact-download operation; the catalog does not infer a GITHUB_TOKEN scope
for that artifact-service operation.

Run each scenario with:

```bash
hubgrard compare examples/scenarios/b-sensitive-write/base examples/scenarios/b-sensitive-write/head --ci
```

| Scenario | Change | Expected decision / exit |
| --- | --- | --- |
| `a-safe` | Identical explicit read | PASS / 0 |
| `b-sensitive-write` | contents read → write | REVIEW_REQUIRED / 1 |
| `c-write-all` | Introduced write-all | BLOCKED / 1 |
| `d-reduction` | write-all → contents read | PASS / 0; verified reductions |
| `e-existing-debt` | Unchanged write-all | PASS_WITH_WARNINGS / 0 |
| `f-unknown-to-write` | Default unknown → contents write | REVIEW_REQUIRED / 1; not a proven increase |
| `g-trigger-change` | push → pull_request_target with contents write | REVIEW_REQUIRED / 1; no permission increase |
| `h-invalid` | Malformed HEAD YAML | INCOMPLETE / 2; prior finding unverified |
| `i-head-policy` | HEAD adds a permissive policy and write-all | BLOCKED / 1; HEAD policy ignored |

The machine-readable expectations are in `scenarios/expected.json` and are
exercised by the CLI tests. Strict/full review can block existing debt; completed
audit mode returns 0 with concerns visible. New output directories are required
for each run because report overwriting is refused.
