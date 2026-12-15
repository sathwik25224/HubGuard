import pytest
from ruamel.yaml import YAML

from privguard.models import InputError
from privguard.parser import entries, parse_workflow, parse_yaml


def test_yaml_12_on_and_locations():
    parsed = parse_workflow(b"on: push\npermissions:\n  contents: read\njobs:\n  on: {}\n")
    assert parsed.triggers == ["push"]
    assert parsed.jobs[0].job_id == "on"
    assert parsed.jobs[0].source_location.line == 5
    assert parsed.permissions[0].start_mark.line == 1


@pytest.mark.parametrize("trigger,expected", [
    ("push", ["push"]),
    ("[push, pull_request, push]", ["pull_request", "push"]),
    ("{workflow_dispatch: {}, push: {branches: [main]}}", ["push", "workflow_dispatch"]),
])
def test_trigger_shapes(trigger, expected):
    assert parse_workflow(f"on: {trigger}\njobs: {{build: {{}}}}".encode()).triggers == expected


@pytest.mark.parametrize("content,code", [
    ("on: push\non: pull_request", "duplicate_key"),
    ("x: {a: 1, a: 2}", "duplicate_key"),
    ("x: {a: 1, 'a': 2}", "duplicate_key"),
    ("x: [{env: {TOKEN: a, TOKEN: b}}]", "duplicate_key"),
    ("x: !custom anything", "unsupported_tag"),
    ("x: !!python/object/apply:os.system [echo bad]", "unsupported_tag"),
    ("x: !!str string", "unsupported_tag"),
    ("x: &a {b: 1}\ny: *a", "unsupported_alias"),
    ("x: &a [*a]", "unsupported_alias"),
    ("x: &a SECRET\ny: &a SECRET", "duplicate_anchor"),
    ("x: {<<: {contents: write}}", "unsupported_merge"),
    ("x: {'<<': {contents: write}}", "unsupported_merge"),
    ("x: 1\n---\nx: 2", "multiple_documents"),
    ("%YAML 1.1\n---\non: push", "unsupported_directive"),
    ("%TAG !e! tag:example.com,2000:\n---\nx: 1", "unsupported_directive"),
    ("x: [broken", "invalid_yaml"),
    ("x: \x00", "invalid_yaml"),
    ("{true: value}", "unsupported_key"),
    ("{[x]: value}", "unsupported_key"),
    ("[]", "invalid_workflow"),
    ("", "invalid_workflow"),
])
def test_unsupported_yaml(content, code):
    with pytest.raises(InputError) as caught:
        parse_yaml(content.encode())
    assert caught.value.code == code


def test_duplicate_location():
    with pytest.raises(InputError) as caught:
        parse_yaml(b"permissions:\n  contents: read\n  contents: write\n")
    assert caught.value.location.line == 3
    assert caught.value.location.column == 3


def test_utf8_required():
    with pytest.raises(InputError, match="UTF-8"):
        parse_yaml(b"x: \xff")


def test_utf8_bom_and_12_directive():
    root = parse_yaml(b"\xef\xbb\xbf%YAML 1.2\n---\non: push\n")
    assert "on" in entries(root)


def test_unused_anchor_is_safe():
    assert "x" in entries(parse_yaml(b"x: &unused value"))


@pytest.mark.parametrize("content,code", [
    (b"x: " + b"[" * 40 + b"0" + b"]" * 40, "depth_limit"),
    (("x: [" + ",".join("0" for _ in range(10001)) + "]").encode(), "token_limit"),
    (b"#" * (256 * 1024 + 1), "file_size_limit"),
])
def test_limits_before_composition(monkeypatch, content, code):
    def must_not_compose(*args, **kwargs):
        pytest.fail("Input limits must be checked before composition")
    monkeypatch.setattr(YAML, "compose", must_not_compose)
    with pytest.raises(InputError) as caught:
        parse_yaml(content)
    assert caught.value.code == code


def test_depth_40_allowed():
    parse_yaml(b"x: " + b"[" * 39 + b"0" + b"]" * 39)


@pytest.mark.parametrize("content,code", [
    ("jobs: {build: {}}", "invalid_triggers"),
    ("on: []\njobs: {build: {}}", "invalid_triggers"),
    ("on: true\njobs: {build: {}}", "invalid_triggers"),
    ("on: [push, 1]\njobs: {build: {}}", "invalid_triggers"),
    ('on: "${{ secrets.X }}"\njobs: {build: {}}', "invalid_triggers"),
    ("on: push\njobs: {}", "invalid_jobs"),
    ("on: push\njobs: []", "invalid_jobs"),
    ("on: push", "invalid_jobs"),
    ("on: push\njobs: {build: null}", "invalid_job"),
    ("on: push\njobs: {'bad/job': {}}", "invalid_job"),
])
def test_workflow_shape(content, code):
    with pytest.raises(InputError) as caught:
        parse_workflow(content.encode())
    assert caught.value.code == code


@pytest.mark.parametrize("content", [
    "on: " + "a" * 129 + "\njobs: {build: {}}",
    "on: [" + ",".join(f"event_{i}" for i in range(65)) + "]\njobs: {build: {}}",
    "on: push\njobs: {" + "a" * 129 + ": {}}",
    "on: " + "a" * 100_000 + "\njobs: {" + ",".join(f"j{i}: {{}}" for i in range(500)) + "}",
])
def test_identifiers_cannot_amplify_reports(content):
    with pytest.raises(InputError) as caught:
        parse_workflow(content.encode())
    assert caught.value.code == "identifier_limit"


def test_identifier_limits_accept_boundary():
    parsed = parse_workflow(("on: [" + ",".join(f"event_{i}" for i in range(64)) + "]\njobs: {" + "a" * 128 + ": {}}").encode())
    assert len(parsed.triggers) == 64
    assert len(parsed.jobs[0].job_id) == 128
