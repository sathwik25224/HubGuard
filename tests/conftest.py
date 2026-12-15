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
