from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_root():
    return FIXTURES


@pytest.fixture
def workflow(tmp_path):
    directory = tmp_path / ".github" / "workflows"
    directory.mkdir(parents=True)

    def write(content="on: push\njobs:\n  build: {}\n", name="ci.yml"):
        path = directory / name
        path.write_bytes(content.encode() if isinstance(content, str) else content)
        return tmp_path

    return write


@pytest.fixture(autouse=True)
def isolated_ai_configuration(monkeypatch):
    # A developer's optional model settings must not create network-dependent tests.
    import os
    for key in tuple(os.environ):
        if key.startswith('HUBGRARD_AI_'):
            monkeypatch.delenv(key)
