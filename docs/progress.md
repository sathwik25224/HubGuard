# Day 1 of 4 — permission declaration reviewer

Implemented in the existing trusted project on 2026-12-15. Initial inspection found
empty source/work/output directories, no applicable AGENTS.md, and an empty,
read-only `.git` placeholder rather than an initialized Git repository. There were
no existing source edits to replace. No Git initialization, push or deployment was
performed. Scanned fixtures are synthetic and are never executed.

## Delivered

- Installable `privguard` command and `python -m privguard`, Python 3.12 metadata,
  pinned parser/pytest/build backend, `uv.lock`, and ignore rules.
- Direct-file discovery with deterministic ordering, count/byte caps, symlink and
  nonregular-file refusal, descriptor-relative reads and change detection.
- Safe YAML 1.2 syntax-tree review with token/depth preflight, source marks,
  duplicate-key/alias/tag/merge/document rejection and fixed diagnostics.
- Declaration modeling, job replacement, absent defaults, special scope validation,
  visible unsupported scopes, PG001–PG003, clean jobs and versioned JSON.
- README setup, report schema, four synthetic fixture repositories and regression
  coverage across discovery, parser, permissions and CLI.

## Exact setup, regression and demo commands

From this project directory, the reproducible project-local setup is:

```bash
python3 -m pip install --no-cache-dir --target work/tooling 'uv==0.9.18'
export UV_CACHE_DIR="$PWD/work/uv-cache"
export UV_PYTHON_INSTALL_DIR="$PWD/work/python"
export UV_PYTHON_BIN_DIR="$PWD/work/python-bin"
export PATH="$PWD/work/tooling/bin:$PATH"
uv python install 3.12
uv sync --locked --python 3.12
source .venv/bin/activate
python --version
pytest -q
privguard scan tests/fixtures/broad --format json > outputs/day1-demo.json
privguard scan tests/fixtures/broad
```

`outputs` is a separate trusted output directory, never a scanned target. The
initial bootstrap created a user-bin Python symlink; it was removed after checking
its exact destination. `UV_PYTHON_BIN_DIR` above prevents that bootstrap side effect.
Dependency downloads needed network access; the scanner has no network integration.

Final regression: **119 passed, 0 skipped, 0 failed** in 0.57 seconds on Python
3.12.12/Linux. `uv sync --locked --offline --python 3.12` also succeeded. The test
log is `outputs/day1-tests.txt`. The earlier 117-test run passed; two added tests
cover repeated-anchor rejection and suppression of source excerpts.

The full suite checks replacement/inheritance, empty/absent blocks, YAML 1.2 `on`,
source lines, special/unknown scopes, duplicate keys, tags, aliases, merge keys,
multiple documents, depth/token/byte/file limits, symlink path components, FIFOs,
file replacement/change races, stable JSON, CLI exits, output redaction, target
content preservation, and the absence of subprocess/network use during a scan.

The broad demo exits 0 with `scan_status: complete`, two jobs, one PG001 and no
diagnostics. `build` is clean; `release` inherits `write-all` from line 3. Restricted
and inherited fixtures exit 0; the duplicate-key fixture exits 2. A nonexistent
target and an empty existing target both exit 2 with distinct statuses.

Packaging verification builds an sdist and wheel and installs the wheel with
hash-locked runtime dependencies into a separate environment:

```bash
uv build --offline --out-dir work/dist
uv venv --offline --python .venv/bin/python work/package-venv
uv export --locked --no-dev --no-emit-project --format requirements-txt --output-file work/runtime-requirements.txt
uv pip install --python work/package-venv/bin/python --require-hashes -r work/runtime-requirements.txt
uv pip install --offline --no-deps --reinstall --python work/package-venv/bin/python work/dist/privguard-0.1.0-py3-none-any.whl
work/package-venv/bin/privguard scan tests/fixtures/broad --format json
```

The first fully offline fresh install needed a missing cached dependency artifact;
the hash-locked dependency install populated it before the wheel check. This setup
requirement is separate from scanner behavior. The final packaging smoke check runs
the installed command outside the source directory and compares its bytes with the
editable command; see `outputs/day1-verification.txt` for the actual result.

## Design decisions

The scanner composes a syntax tree only after byte/token/container-depth checks;
it never constructs arbitrary YAML objects. This preserves `on`, avoids YAML 1.1
coercion, and retains key locations. Pure-Python parsing makes behavior independent
of the optional native parser installed transitively. Repeated anchors are rejected
before composition because ruamel otherwise emits a warning containing source text.

No absent block is treated as `{}`. Explicit job blocks replace workflow blocks,
including explicit empty blocks. Omitted configurable scopes are `none`; both
blocks absent produces unknown default. Explicit invalid blocks stay invalid and
do not fall back to a parent. Special scope levels follow the frozen documented
catalog; unsupported scope identifiers remain visible and make scans incomplete.

Rules distinguish broad grants from capabilities needing human review. PG001 is
one finding per job selecting `write-all`; PG002 covers explicit `contents`,
`packages` and `id-token` writes without duplicating shorthand expansion; PG003 is
the absent-default signal. OIDC capability is never represented as established
cloud access. Runtime access remains unknown for every trigger, including
`pull_request_target`.

The CLI emits stdout only and never writes into the target. Diagnostics use fixed
messages rather than YAML excerpts or OS exception strings. All reported target
paths are relative and all untrusted output strings are ASCII-escaped. Job/trigger
identifiers are validated before serialization. No timestamps or machine paths
enter JSON, making it useful for later comparisons.

## Unsupported and unverified behavior

Explicit tags (including built-ins), aliases, merge keys, multiple documents,
duplicate keys/anchors, non-string mapping keys, non-UTF-8 input and non-1.2 YAML
directives are unsupported. These restrictions also apply in unrelated workflow
sections. Nested workflow paths are not followed. Workflows over a limit are
incomplete; malformed YAML/basic shape rejects that file while other files continue.

There is no complete Actions schema validator, policy gate, automatic remediation,
expression evaluation, reusable-workflow resolution, action inspection, secret
inspection, repository-setting lookup, runtime validation or cloud authorization
check. `models: read` is retained as a documented compatibility entry. Scope support
can differ by GitHub product/version and this scanner does not probe services.

Linux is the verified platform. Windows secure traversal is unsupported and fails
closed; macOS and other POSIX variants are unverified. The checks resist common
symlink/replacement races but do not create an atomic snapshot of a directory under
concurrent modification or validate a hostile filesystem implementation. Large
directory enumeration time is not separately capped; stored candidate names are
bounded to 100. Network-filesystem behavior and actual GitHub runtime grants are
unverified. Empty findings are never a runtime-safety claim.

## Next steps for the remaining milestones

1. Add comparison/baseline handling keyed by schema version, file, job and scope,
   retaining incomplete/unsupported states rather than interpreting them as removals.
2. Design explicit policy configuration and exit 1 behavior, with separately tested
   severity/capability decisions and expanded sensitive-scope review if requested.
3. Improve local reusable-workflow context and catalog maintenance without executing
   workflows or adding service dependence; expand fixture and platform coverage.
