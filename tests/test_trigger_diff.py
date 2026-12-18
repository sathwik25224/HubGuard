import pytest

from hubgrard.comparison.change_classifier import compare_snapshots
from hubgrard.comparison.snapshot import build_snapshot


@pytest.mark.parametrize(
    "old,new,field",
    [
        ("on: push", "on: pull_request_target", "triggers"),
        (
            "on: {push: {branches: [main]}}",
            "on: {push: {branches: [release]}}",
            "trigger_configuration",
        ),
        (
            "on: {push: {paths: [src]}}",
            "on: {push: {paths: [docs]}}",
            "trigger_configuration",
        ),
        ("runs-on: ubuntu-latest", "runs-on: self-hosted", "runner"),
        ("environment: test", "environment: production", "environment"),
        ("actions/checkout@v4", "actions/checkout@v5", "actions"),
    ],
)
def test_context_changes_without_disclosing_values(workflow, old, new, field):
    text = "on: push\npermissions: {contents: write}\njobs:\n  build:\n    runs-on: ubuntu-latest\n    environment: test\n    steps:\n      - uses: actions/checkout@v4\n"
    if old.startswith("on:"):
        text = text.replace("on: push", old)
    root = workflow(text)
    a = build_snapshot(str(root))
    workflow(text.replace(old, new))
    b = build_snapshot(str(root))
    changes = compare_snapshots(a, b)
    assert field in changes["trigger_changes"][0]["changed_fields"]
    assert changes["trigger_changes"][0]["sensitive_access_present"]
    assert all(
        c["change_type"] == "PERMISSION_UNCHANGED"
        for c in changes["permission_changes"]
    )


@pytest.mark.parametrize(
    "trigger",
    ["pull_request", "workflow_dispatch", "workflow_run", "schedule", "release"],
)
def test_other_trigger_names(workflow, trigger):
    source = "on: push\npermissions: {contents: read}\njobs: {build: {}}"
    root = workflow(source)
    a = build_snapshot(str(root))
    workflow(source.replace("on: push", "on: " + trigger))
    b = build_snapshot(str(root))
    result = compare_snapshots(a, b)
    assert result["trigger_changes"][0]["current_triggers"] == [trigger]
    assert not result["trigger_changes"][0]["sensitive_access_present"]
