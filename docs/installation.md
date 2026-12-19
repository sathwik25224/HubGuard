# Installation and distribution verification

Hubgrard requires Python `>=3.12,<3.13`. Linux/POSIX is the verified platform.
The project is a local release candidate, not an uploaded PyPI distribution.

## Reproducible development setup

From the trusted project root:

```bash
uv sync --locked --group build --python 3.12
source .venv/bin/activate
hubgrard --version
hubgrard --help
hubgrard doctor
pytest -q
```

Runtime dependencies are pinned ruamel.yaml, Jinja2 and jsonschema. pytest and
coverage are separate development dependencies; hatchling is the pinned build
backend. `uv.lock` includes resolved versions and hashes. After the required
packages are cached, add `--offline` to uv operations; scanning, verification,
report rendering and the demo do not need network services.

## Local source or wheel installation

```bash
python3.12 -m venv .venv-test
source .venv-test/bin/activate
python -m pip install .
hubgrard doctor
```

To build and install a wheel:

```bash
uv build --no-build-isolation --out-dir dist
python3.12 -m venv .venv-wheel
.venv-wheel/bin/python -m pip install dist/hubgrard-1.0.0rc1-py3-none-any.whl
.venv-wheel/bin/hubgrard --version
.venv-wheel/bin/hubgrard demo --out outputs/wheel-demo
```

Run builds from the synchronized build environment. The wheel contains packaged
policies, closed JSON schemas, action catalog, templates, CSS and synthetic demo
resources. It must work outside the source working directory. Generated reports,
approval state, caches and virtual environments are excluded from distribution.
No build command publishes a package or creates a GitHub release.

Choose a private external approval directory. Existing stores must be owned by
the current user, directories mode 0700 and files mode 0600. Do not repair an
unexpected or tampered history by blindly changing permissions/deleting records.
Investigate and restore from a trusted backup. Earlier releases had no approval
store; there is no automatic migration or legacy command alias.
