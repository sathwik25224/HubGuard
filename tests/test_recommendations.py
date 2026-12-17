import pytest

from hubgrard.analysis.context_analyzer import analyze_context
from hubgrard.cli import scan
from hubgrard.parser import parse_yaml
from hubgrard.remediation.recommendation_engine import recommend


@pytest.mark.parametrize(
    "permission,status,patch",
    [
        ("write-all", "POTENTIALLY_EXCESSIVE", True),
        ("read-all", "POTENTIALLY_EXCESSIVE", True),
        ("{}", "REQUIRED_BY_RULE", False),
        ("{contents: read}", "NO_CHANGE_RECOMMENDED", False),
        ("", "INSUFFICIENT_EVIDENCE", False),
    ],
)
def test_recommendation(workflow, permission, status, patch):
    text = (
        "on: push\n"
        + (f"permissions: {permission}\n" if permission else "")
        + "jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
    )
    root = workflow(text)
    result = recommend(
        scan(str(root)).jobs[0], analyze_context(parse_yaml(text.encode()), "build")
    )
    assert result.status == status and result.patch_eligible == patch
    assert result.candidate_permissions == {"contents": "read"}
