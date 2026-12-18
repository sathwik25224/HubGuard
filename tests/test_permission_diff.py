import pytest

from hubgrard.comparison.change_classifier import compare_snapshots
from hubgrard.comparison.snapshot import build_snapshot


def pair(tmp_path, before, after):
    snapshots = []
    for name, text in [("base", before), ("head", after)]:
        path = tmp_path / name / ".github/workflows"
        path.mkdir(parents=True)
        (path / "ci.yml").write_text(text)
        snapshots.append(build_snapshot(str(tmp_path / name)))
    return snapshots


def yaml(permissions, extra=""):
    return (
        "on: push\n"
        + ("permissions: " + permissions + "\n" if permissions else "")
        + "jobs:\n  build:\n    runs-on: ubuntu-latest\n"
        + extra
        + "    steps:\n      - uses: actions/checkout@v4\n"
    )


@pytest.mark.parametrize(
    "a,b,expected",
    [
        ("{contents: read}", "{contents: write}", "PERMISSION_INCREASED"),
        ("write-all", "{contents: read}", "PERMISSION_REDUCED"),
        ("", "{contents: write}", "UNKNOWN_TO_EXPLICIT_WRITE"),
        ("{contents: write}", "", "PERMISSION_UNKNOWN"),
        ("{}", "{contents: read}", "PERMISSION_INCREASED"),
        ("read-all", "{contents: read}", "PERMISSION_UNCHANGED"),
    ],
)
def test_permission_transitions(tmp_path, a, b, expected):
    old, new = pair(tmp_path, yaml(a), yaml(b))
    result = compare_snapshots(old, new)
    row = next(r for r in result["permission_changes"] if r["scope"] == "contents")
    assert row["change_type"] == expected


def test_removal_reveals_inheritance(tmp_path):
    old, new = pair(
        tmp_path,
        yaml("write-all", "    permissions: {contents: read}\n"),
        yaml("write-all"),
    )
    r = compare_snapshots(old, new)
    assert any(
        c["change_type"] == "PERMISSION_SOURCE_CHANGED" for c in r["permission_changes"]
    )
    assert any(
        c["scope"] == "contents" and c["change_type"] == "PERMISSION_INCREASED"
        for c in r["permission_changes"]
    )


def test_added_removed_jobs_and_workflows(tmp_path):
    old, new = pair(tmp_path, yaml("{}"), yaml("{}").replace("build:", "renamed:"))
    changes = compare_snapshots(old, new)
    assert {c["change_type"] for c in changes["structure_changes"]} == {
        "JOB_ADDED",
        "JOB_REMOVED",
    }
    path = tmp_path / "head/.github/workflows/ci.yml"
    path.rename(path.with_name("renamed.yml"))
    changes = compare_snapshots(old, build_snapshot(str(tmp_path / "head")))
    assert {"WORKFLOW_ADDED", "WORKFLOW_REMOVED"} <= {
        c["change_type"] for c in changes["structure_changes"]
    }


def test_formatting_order_and_override(tmp_path):
    old, new = pair(
        tmp_path,
        yaml("{contents: read, issues: none}"),
        yaml("{issues: none, contents: read}").replace(
            "on: push", "\n# comment\non: push"
        ),
    )
    changes = compare_snapshots(old, new)
    assert all(
        c["change_type"] == "PERMISSION_UNCHANGED"
        for c in changes["permission_changes"]
    )
    assert changes["trigger_changes"] == []
