import copy

from hubgrard.comparison.change_classifier import compare_snapshots
from hubgrard.comparison.finding_diff import finding_changes
from hubgrard.comparison.snapshot import build_snapshot


def test_line_movement_preserves_identity(workflow):
    text = "on: push\npermissions: write-all\njobs: {build: {}}\n"
    root = workflow(text)
    a = build_snapshot(str(root))
    workflow("\n# shift\n" + text)
    b = build_snapshot(str(root))
    result = finding_changes(a.data, b.data)
    assert result[0]["status"] == "UNCHANGED"
    modified = copy.deepcopy(b.data)
    modified["workflows"][0]["jobs"][0]["findings"][0]["severity"] = "notice"
    assert finding_changes(a.data, modified)[0]["status"] == "MODIFIED"


def test_malformed_head_never_resolves_findings(workflow):
    root = workflow("on: push\npermissions: write-all\njobs: {build: {}}")
    a = build_snapshot(str(root))
    workflow("on: [broken")
    b = build_snapshot(str(root))
    changes = compare_snapshots(a, b)
    assert changes["analysis_status"] == "incomplete"
    assert {f["status"] for f in changes["finding_changes"]} == {"UNVERIFIED"}
    assert not changes["permission_changes"] and not changes["structure_changes"]


def test_real_resolution_and_new_findings(workflow):
    root = workflow("on: push\npermissions: write-all\njobs: {build: {}}")
    a = build_snapshot(str(root))
    workflow("on: push\npermissions: {}\njobs: {build: {}}")
    b = build_snapshot(str(root))
    assert finding_changes(a.data, b.data)[0]["status"] == "RESOLVED"
    assert finding_changes(b.data, a.data)[0]["status"] == "NEW"


def test_explanation_prose_never_changes_identity(fixture_root):
    old = build_snapshot(str(fixture_root / "broad")).data
    new = copy.deepcopy(old)
    for workflow in new["workflows"]:
        for job in workflow["jobs"]:
            for finding in job["findings"]:
                finding["reason"] = "An independently reworded explanation."
    assert all(c["status"] == "UNCHANGED" for c in finding_changes(old, new))
