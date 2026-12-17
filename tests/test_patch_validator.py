import pytest

from hubgrard.remediation.patch_validator import validate_patch

BASE = b"on: push\npermissions: write-all\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n  sibling:\n    permissions: {}\n    steps: []\n"
PROPOSED = BASE.replace(
    b"    runs-on:", b"    permissions:\n      contents: read\n    runs-on:"
)


def test_valid_patch():
    assert validate_patch(BASE, PROPOSED, "build")


@pytest.mark.parametrize(
    "proposed",
    [
        PROPOSED.replace(b"on: push", b"on: pull_request"),
        PROPOSED.replace(b"permissions: {}", b"permissions: write-all"),
        PROPOSED.replace(b"contents: read", b"contents: write"),
        PROPOSED.replace(b"checkout@v4", b"checkout@v5"),
        b"not yaml",
        PROPOSED.replace(b"    runs-on:", b"    env: {TOKEN: evil}\n    runs-on:"),
    ],
)
def test_rejects_other_changes(proposed):
    assert not validate_patch(BASE, proposed, "build")


def test_rejects_increase_and_unknown_defaults():
    assert not validate_patch(
        BASE.replace(b"permissions: write-all", b"permissions: {}"), PROPOSED, "build"
    )
    assert not validate_patch(
        BASE.replace(b"permissions: write-all\n", b""), PROPOSED, "build"
    )
