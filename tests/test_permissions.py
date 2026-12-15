import pytest

from privguard.cli import scan
from privguard.parser import parse_workflow
from privguard.permissions import SCOPE_LEVELS, parse_permissions, resolve_permissions


def block(value):
    parsed = parse_workflow(f"on: push\npermissions: {value}\njobs: {{build: {{}}}}".encode())
    return parse_permissions(parsed.permissions, ".github/workflows/ci.yml")


def test_workflow_write_all_and_job_replacement(fixture_root):
    report = scan(str(fixture_root / "broad"))
    assert report.scan_status == "complete"
    build, release = report.jobs
    assert build.job_id == "build" and release.job_id == "release"
    assert build.permission_source == "job"
    assert build.job_permissions.kind == "mapping"
    permissions = {p.scope: p for p in build.permissions}
    assert permissions["contents"].declared_level == "read"
    assert permissions["contents"].source_location.line == 8
    assert permissions["packages"].declared_level == "none"
    assert permissions["packages"].derivation == "omitted"
    assert permissions["packages"].source_location.line == 7
    assert build.findings == []
    assert release.permission_source == "workflow"
    assert release.job_permissions.kind == "absent"
    assert [(f.rule_id, f.scope) for f in release.findings] == [("PG001", "*")]
    assert release.findings[0].source_location.line == 3
    assert all(job.runtime_access == "unknown" for job in report.jobs)


def test_empty_mapping_and_absent_are_distinct(fixture_root):
    restricted = scan(str(fixture_root / "restricted"))
    isolated = next(job for job in restricted.jobs if job.job_id == "isolated")
    assert all(item.declared_level == "none" for item in isolated.permissions)
    assert isolated.findings == []
    unknown = scan(str(fixture_root / "inherited")).jobs[0]
    assert unknown.permission_source == "default"
    assert unknown.triggers == ["pull_request_target"]
    assert unknown.permissions[0].declared_level == "unknown"
    assert unknown.findings[0].rule_id == "PG003"
    assert unknown.findings[0].source_location is None


@pytest.mark.parametrize("value,expected", [("{}", "empty"), ("read-all", "read-all"), ("write-all", "write-all"), ("{contents: read}", "mapping")])
def test_valid_block_types(value, expected):
    parsed, errors = block(value)
    assert parsed.kind == expected
    assert errors == []


@pytest.mark.parametrize("value", ["null", "true", "[]", "42", "read", '"${{ inputs.permissions }}"'])
def test_invalid_permission_blocks(value):
    parsed, errors = block(value)
    assert parsed.kind == "invalid"
    assert not parsed.valid
    assert errors[0].code == "invalid_permissions"


@pytest.mark.parametrize("scope,level,valid", [
    ("id-token", "read", False), ("id-token", "write", True), ("id-token", "none", True),
    ("contents", "admin", False), ("contents", "true", False), ("contents", "[]", False),
    ("models", "write", False), ("models", "read", True),
    ("vulnerability-alerts", "write", False), ("vulnerability-alerts", "read", True),
    ("copilot-requests", "read", False), ("copilot-requests", "write", True),
    ("artifact-metadata", "write", True), ("code-quality", "write", True),
])
def test_scope_syntax(scope, level, valid):
    parsed, errors = block(f"{{{scope}: {level}}}")
    assert parsed.valid == valid
    assert bool(errors) != valid


def test_unknown_scopes_remain_visible(workflow):
    report = scan(str(workflow("on: push\npermissions: {future-scope: write}\njobs: {build: {}}")))
    assert report.scan_status == "incomplete"
    unknown = next(p for p in report.jobs[0].permissions if p.scope == "future-scope")
    assert unknown.declared_level == "write"
    assert unknown.supported is False
    assert report.jobs[0].assessment == "incomplete"
    assert report.diagnostics[0].code == "unsupported_scope"


def test_invalid_workflow_scope_is_not_hidden_by_job_override(workflow):
    report = scan(str(workflow("on: push\npermissions: {unknown-scope: read}\njobs: {build: {permissions: {}}}")))
    assert report.scan_status == "incomplete"
    assert report.workflows[0].workflow_permissions.declarations[0].scope == "unknown-scope"
    assert report.jobs[0].permission_source == "job"
    assert report.jobs[0].findings == []


def test_explicit_capabilities_and_oidc(workflow):
    report = scan(str(workflow("on: push\npermissions: {contents: write, packages: write, id-token: write, issues: write}\njobs: {build: {}}")))
    findings = report.jobs[0].findings
    assert len(findings) == 3
    assert {f.scope for f in findings} == {"contents", "packages", "id-token"}
    assert all(f.rule_id == "PG002" and f.category == "capability_review" for f in findings)
    oidc = next(f for f in findings if f.scope == "id-token")
    assert "requesting an OIDC token" in oidc.reason
    assert "does not establish cloud access" in oidc.reason


@pytest.mark.parametrize("value", ["write-all", "read-all"])
def test_shorthand_special_scope_expansion(value):
    workflow, _ = block(value)
    absent, _ = parse_permissions(None, "ci.yml")
    _, _, permissions = resolve_permissions(workflow, absent)
    actual = {p.scope: p.declared_level for p in permissions}
    assert set(actual) == set(SCOPE_LEVELS)
    assert actual["vulnerability-alerts"] == "read"
    assert actual["models"] == "read"
    assert actual["id-token"] == ("write" if value == "write-all" else "none")
    assert all(level in SCOPE_LEVELS[scope] for scope, level in actual.items())


def test_explicit_empty_job_replaces_write_all(workflow):
    report = scan(str(workflow("on: push\npermissions: write-all\njobs: {build: {permissions: {}}}")))
    assert all(p.declared_level == "none" for p in report.jobs[0].permissions)
    assert report.jobs[0].findings == []


def test_null_job_is_invalid_not_inherited(workflow):
    report = scan(str(workflow("on: push\npermissions: write-all\njobs: {build: {permissions: null}}")))
    assert report.scan_status == "incomplete"
    assert report.jobs[0].permission_source == "job"
    assert report.jobs[0].findings == []
    assert report.jobs[0].permissions[0].derivation == "invalid"
