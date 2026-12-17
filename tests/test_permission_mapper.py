import pytest

from hubgrard.analysis.context_analyzer import analyze_context
from hubgrard.analysis.permission_mapper import load_catalog, map_permissions
from hubgrard.parser import parse_yaml


@pytest.mark.parametrize(
    "action,expected",
    [
        ("checkout@v4", {"contents": "read"}),
        ("setup-python@v5", {"contents": "read"}),
        ("setup-node@v4", {"contents": "read"}),
        ("download-artifact@v4", {}),
        ("checkout@v99", {}),
    ],
)
def test_catalog_mapping(action, expected):
    c = analyze_context(
        parse_yaml(
            f"on: push\njobs:\n  build:\n    steps:\n      - uses: actions/{action}\n".encode()
        ),
        "build",
    )
    assert map_permissions(c.evidence) == expected


def test_catalog_provenance():
    for rule in load_catalog().values():
        assert rule["documentation"].startswith("https://github.com/actions/")
        assert rule["conditions"] and rule["limitations"] and rule["rule_version"]


@pytest.mark.parametrize(
    "action,inputs,confidence,candidate",
    [
        ("upload-artifact@v4", "path: dist", "high", {}),
        ("upload-artifact@v4", "name: only", "medium", {}),
        ("download-artifact@v4", "github-token: fake", "low", {}),
        ("download-artifact@v4", "run-id: 123", "medium", {}),
        ("setup-python@v5", "python-version: '3.12'", "high", {"contents": "read"}),
        ("setup-node@v4", "node-version: '22'", "high", {"contents": "read"}),
        ("setup-python@v5", "python-version: invalid", "medium", {}),
        ("checkout@v4", "ssh-key: fake", "low", {}),
    ],
)
def test_input_conditions(action, inputs, confidence, candidate):
    content = f"on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/{action}\n        with: {{{inputs}}}\n"
    c = analyze_context(parse_yaml(content.encode()), "build")
    assert c.confidence == confidence
    assert map_permissions(c.evidence) == candidate


def test_cross_run_condition_is_not_assigned_to_github_token():
    content = b"on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/download-artifact@v4\n        with: {run-id: 123, github-token: synthetic}\n"
    c = analyze_context(parse_yaml(content), "build")
    conditional = c.evidence[0].conditional_permissions
    assert conditional[0]["permissions"] == {"actions": "read"}
    assert conditional[0]["credential"] == "supplied_token"
    assert map_permissions(c.evidence) == {} and c.confidence == "low"
