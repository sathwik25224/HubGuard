import copy
import json

import pytest
from day4_helpers import WORKFLOW, context

from hubgrard.context.context_validator import validate_context
from hubgrard.context.fingerprint import combined
from hubgrard.drift.detector import detect
from hubgrard.models import InputError


@pytest.mark.parametrize(
    "content",
    [
        WORKFLOW,
        "# comment\n" + WORKFLOW,
        WORKFLOW.replace(
            "permissions:\n  contents: write", "permissions: {contents: write}"
        ),
        WORKFLOW.replace("on: push", "on: [push]"),
        WORKFLOW.replace("on: push", "on: {push: null}"),
    ],
)
def test_cosmetic_equivalence(tmp_path, content):
    a, b = context(tmp_path), context(tmp_path, content, "second")
    assert a["context_fingerprint"] == b["context_fingerprint"]
    assert detect(a, b) == []


@pytest.mark.parametrize(
    ("old", "new", "category"),
    [
        ("actions/checkout@v4", "actions/checkout@v5", "ACTION_VERSION_CHANGED"),
        ("actions/checkout@v4", "example/another@v1", "ACTION_ADDED"),
        ("on: push", "on: pull_request", "TRIGGER_CHANGED"),
        ("ubuntu-latest", "windows-latest", "RUNNER_CHANGED"),
        ("environment: demonstration", "environment: staging", "ENVIRONMENT_CHANGED"),
        ("contents: write", "contents: read", "PERMISSION_CHANGED"),
        (
            "    environment:",
            "    if: github.ref == 'refs/heads/main'\n    environment:",
            "CONDITION_CHANGED",
        ),
        (
            "    environment:",
            "    needs: other\n    environment:",
            "JOB_DEPENDENCY_CHANGED",
        ),
        (
            "    environment:",
            "    defaults: {run: {shell: bash}}\n    environment:",
            "WORKFLOW_DEFAULT_CHANGED",
        ),
        (
            "    environment:",
            "    concurrency: release\n    environment:",
            "OTHER_CONTEXT_CHANGED",
        ),
        (
            "    environment:",
            '    env: {TOKEN: "${{ secrets.CUSTOM_TOKEN }}"}\n    environment:',
            "AUTHENTICATION_CONTEXT_CHANGED",
        ),
        (
            "      - uses: actions/checkout@v4",
            "      - uses: actions/checkout@v4\n        with: {persist-credentials: false}",
            "ACTION_INPUT_CHANGED",
        ),
    ],
)
def test_component_changes(tmp_path, old, new, category):
    a, b = context(tmp_path), context(tmp_path, WORKFLOW.replace(old, new), "second")
    assert a["context_fingerprint"] != b["context_fingerprint"]
    assert category in {c["category"] for c in detect(a, b)}


def test_script_whitespace_order_and_secrets(tmp_path):
    original = (
        WORKFLOW
        + "      - run: echo  SECRET_SENTINEL\n        env: {TOKEN: ENV_SENTINEL}\n"
    )
    a = context(tmp_path, original)
    b = context(tmp_path, original.replace("echo  ", "echo "), "second")
    assert "SCRIPT_CHANGED" in {c["category"] for c in detect(a, b)}
    assert "SECRET_SENTINEL" not in json.dumps(a)
    assert "ENV_SENTINEL" not in json.dumps(a)
    changed = WORKFLOW + "      - uses: example/another@v1\n"
    a = context(tmp_path, changed, "third")
    b = context(
        tmp_path,
        changed.replace("actions/checkout@v4", "TMP")
        .replace("example/another@v1", "actions/checkout@v4")
        .replace("TMP", "example/another@v1"),
        "fourth",
    )
    assert "ACTION_ORDER_CHANGED" in {c["category"] for c in detect(a, b)}


@pytest.mark.parametrize(
    "key",
    [
        "schema_version",
        "algorithm",
        "repository_id",
        "job_id",
        "workflow",
        "context_fingerprint",
    ],
)
def test_tampered_bindings(tmp_path, key):
    data = context(tmp_path)
    data[key] = "wrong"
    with pytest.raises(InputError):
        validate_context(data)


def test_missing_empty_and_unknown_fields(tmp_path):
    absent = context(
        tmp_path, WORKFLOW.replace("permissions:\n  contents: write\n", "")
    )
    empty = context(
        tmp_path,
        WORKFLOW.replace("permissions:\n  contents: write", "permissions: {}"),
        "second",
    )
    assert absent["analysis_status"] == "incomplete"
    assert empty["analysis_status"] == "complete"
    unknown = context(
        tmp_path,
        WORKFLOW.replace("    environment:", "    unsupported: true\n    environment:"),
        "third",
    )
    assert unknown["analysis_status"] == "incomplete"


def test_digest_does_not_authenticate(tmp_path):
    data = copy.deepcopy(context(tmp_path))
    data["repository_id"] = "other/project"
    data["context_fingerprint"] = combined(data)
    # A locally rewritten digest is structurally valid; fresh target binding is required by approve.
    validate_context(data)
