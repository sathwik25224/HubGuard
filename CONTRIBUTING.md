# Contributing

Use Python 3.12 and the checked-in `uv.lock` from a trusted checkout:

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
pytest -q
coverage run --branch --source=src/hubgrard -m pytest -q
coverage report
uv build --no-build-isolation --out-dir dist
```

Use pytest fixtures containing synthetic workflows. Never execute target workflows,
read real secrets or write test approvals into a real store. Run the isolated demo
with `hubgrard demo --out outputs/contributor-demo` and choose fresh output paths.
Existing reports are never overwritten.

Keep logic in the existing discovery, parser, analysis, policy and reporting
boundaries. Use explicit types, bounded input, fixed sanitized errors, closed
schemas and deterministic ordering. Preserve declaration/runtime distinctions.
Ruff checks use `--select E4,E7,E9,F,I,UP,B`; format changed Python files with Ruff.
The legacy code has some existing formatting differences; avoid unrelated rewrites.
Bandit and dependency/secret scans supplement tests, not replace review.

Changes to canonicalization or stored contracts need an explicit schema/version
strategy and compatibility tests. Never silently migrate or reapprove existing
records. Test malformed records, resource limits, symlinks, output boundaries,
expiry, concurrent writes and HTML/terminal escaping. Policy tests must establish
that incomplete analysis fails closed and approvals cannot override mandatory blocks.

A pull request should explain the concrete behavior change, validation actually
run, compatibility effects, remaining limits and any dependency change. Preserve
unrelated edits and do not commit generated outputs, local snapshots, approval
journals, caches or credentials. Do not claim a skipped check as passing. Public
release and licensing remain owner decisions; no license has been selected yet.
