import json

import pytest
from test_permission_diff import pair, yaml

from hubgrard.policy.decisions import decide
from hubgrard.reporting.comparison_report import review


def run(tmp_path, before, after, **kwargs):
    pair(tmp_path, before, after)
    return review(str(tmp_path / "base"), str(tmp_path / "head"), **kwargs)


@pytest.mark.parametrize(
    "before,after,decision",
    [
        ("{contents: read}", "{contents: read}", "PASS"),
        ("{contents: read}", "{contents: write}", "REVIEW_REQUIRED"),
        ("{contents: read}", "write-all", "BLOCKED"),
        ("write-all", "{contents: read}", "PASS"),
        ("write-all", "write-all", "PASS_WITH_WARNINGS"),
        ("", "{contents: write}", "REVIEW_REQUIRED"),
    ],
)
def test_default_decisions(tmp_path, before, after, decision):
    assert run(tmp_path, yaml(before), yaml(after))["decision"] == decision


def test_full_and_audit_modes(tmp_path):
    run(tmp_path, yaml("write-all"), yaml("write-all"))
    base, head = str(tmp_path / "base"), str(tmp_path / "head")
    assert review(base, head, mode="full_repository")["decision"] == "BLOCKED"
    audit = review(base, head, mode="audit")
    assert audit["decision"] == "PASS_WITH_WARNINGS"
    assert not audit["policy"]["enforced"]
    (tmp_path / "head/.github/workflows/ci.yml").write_text("on: [")
    assert review(base, head, mode="audit")["decision"] == "INCOMPLETE"


def test_context_changed_with_write_requires_review(tmp_path):
    r = run(
        tmp_path,
        yaml("{contents: write}"),
        yaml("{contents: write}").replace("on: push", "on: pull_request_target"),
    )
    assert r["decision"] == "REVIEW_REQUIRED"
    assert r["summary"]["permission_increases"] == 0
    assert r["trigger_changes"]


def test_head_policy_cannot_weaken_packaged_policy(tmp_path):
    run(tmp_path, yaml("{contents: read}"), yaml("write-all"))
    path = tmp_path / "head/policies"
    path.mkdir()
    (path / "default.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "name": "Ignore all",
                "mode": "audit",
                "rules": [],
            }
        )
    )
    assert (
        review(str(tmp_path / "base"), str(tmp_path / "head"))["decision"] == "BLOCKED"
    )
    assert (
        review(
            str(tmp_path / "base"),
            str(tmp_path / "head"),
            policy_path=str(path / "default.json"),
        )["decision"]
        == "INCOMPLETE"
    )


@pytest.mark.parametrize(
    "policy,expected", [("strict", "BLOCKED"), ("development", "PASS_WITH_WARNINGS")]
)
def test_other_policies(tmp_path, policy, expected):
    assert (
        run(tmp_path, yaml("{}"), yaml("write-all"), policy_path=policy)["decision"]
        == expected
    )


@pytest.mark.parametrize(
    "actions,audit,complete,expected",
    [
        (["BLOCK", "REVIEW"], False, True, "BLOCKED"),
        (["REVIEW"], False, True, "REVIEW_REQUIRED"),
        (["WARN"], False, True, "PASS_WITH_WARNINGS"),
        (["ALLOW"], False, True, "PASS"),
        (["BLOCK"], True, True, "PASS_WITH_WARNINGS"),
        (["BLOCK"], True, False, "INCOMPLETE"),
    ],
)
def test_decision_priority(actions, audit, complete, expected):
    assert (
        decide(complete, [{"status": "VIOLATED", "action": a} for a in actions], audit)[
            0
        ]
        == expected
    )


def test_custom_rule_categories(tmp_path):
    from hubgrard.policy.loader import load_policy

    r = run(
        tmp_path,
        yaml("{contents: read}"),
        yaml("{contents: write}").replace("actions/checkout@v4", "vendor/action@v1"),
    )
    policy = load_policy("strict")
    file = tmp_path / "trusted.json"
    file.write_text(json.dumps(policy))
    result = review(
        str(tmp_path / "base"), str(tmp_path / "head"), policy_path=str(file)
    )
    ids = {p["rule_id"] for p in result["policy_results"] if p["status"] == "VIOLATED"}
    mutable = next(p["id"] for p in policy["rules"] if p["type"] == "mutable_action")
    assert mutable in ids
    assert r["decision"] == "REVIEW_REQUIRED"


def test_policy_results_not_claimed_passed_when_analysis_failed(tmp_path):
    result = run(tmp_path, yaml("write-all"), "on: [")
    assert result["decision"] == "INCOMPLETE"
    assert result["policy_results"] == []
    assert result["policy"]["rules_evaluated"] == 0
    assert result["policy"]["rules_passed"] == 0


@pytest.mark.parametrize(
    "rule_type,before,after,extra",
    [
        ("missing_explicit", "{contents: read}", "", {}),
        ("unknown_permissions", "{contents: read}", "", {}),
        ("new_job_sensitive", "{contents: read}", "{issues: write}", {}),
        (
            "sensitive_permission",
            "{contents: read}",
            "{packages: write}",
            {"scope": "packages", "access": "write"},
        ),
        (
            "restrict_scope",
            "{contents: read}",
            "{issues: write}",
            {"scope": "issues", "access": "read"},
        ),
    ],
)
def test_selected_rule_types(tmp_path, rule_type, before, after, extra):
    run(tmp_path, yaml(before), yaml(after).replace("build:", "new_job:"))
    rule = dict(
        id="ORG-RULE",
        name="Test rule",
        type=rule_type,
        enabled=True,
        severity="medium",
        action="review",
        **extra,
    )
    policy = {
        "schema_version": "1.0",
        "name": "Selected category",
        "mode": "new_changes",
        "rules": [rule],
    }
    path = tmp_path / "trusted.json"
    path.write_text(json.dumps(policy))
    result = review(
        str(tmp_path / "base"), str(tmp_path / "head"), policy_path=str(path)
    )
    assert result["decision"] == "REVIEW_REQUIRED"
    assert result["policy_results"][0]["rule_id"] == "ORG-RULE"


def test_policy_result_limit_is_incomplete(tmp_path, monkeypatch):
    import hubgrard.policy.engine as engine

    monkeypatch.setattr(engine, "MAX_POLICY_RESULTS", 1)
    result = run(tmp_path, yaml("{}"), yaml("write-all"))
    assert result["decision"] == "INCOMPLETE"
    assert any(d["code"] == "policy_result_limit" for d in result["diagnostics"])
