from datetime import timedelta

import pytest
from day4_helpers import NOW, WORKFLOW, make_repo, setup_approval

from hubgrard.reporting.comparison_report import review


def test_valid_approval_cannot_override_block(tmp_path):
    root, _, store, _, _ = setup_approval(
        tmp_path,
        WORKFLOW.replace("permissions:\n  contents: write", "permissions: write-all"),
    )
    result = review(
        None,
        str(root),
        policy_path="approval",
        repository_id="demo/project",
        approvals_path=str(store.path),
        clock=lambda: NOW,
    )
    assert result["approval_review"]["results"][0]["status"] == "VALID"
    assert result["decision"] == "BLOCKED"


@pytest.mark.parametrize(
    ("mode", "decision"), [(None, "REVIEW_REQUIRED"), ("audit", "PASS_WITH_WARNINGS")]
)
def test_expired_policy_modes(tmp_path, mode, decision):
    root, _, store, _, _ = setup_approval(tmp_path)
    result = review(
        None,
        str(root),
        policy_path="approval",
        mode=mode,
        repository_id="demo/project",
        approvals_path=str(store.path),
        clock=lambda: NOW + timedelta(days=30),
    )
    assert result["decision"] == decision


def test_policy_enforcement_optional_and_review_versions_distinct(tmp_path):
    root, _ = make_repo(tmp_path)
    original = review(str(root), str(root))
    monitored = review(
        str(root),
        str(root),
        repository_id="demo/project",
        approvals_path=str(tmp_path / "store"),
        clock=lambda: NOW,
    )
    enforced = review(
        str(root),
        str(root),
        repository_id="demo/project",
        approvals_path=str(tmp_path / "store"),
        require_approvals=True,
        clock=lambda: NOW,
    )
    assert original["schema_version"] == "3.2"
    assert monitored["schema_version"] == "4.2"
    assert monitored["decision"] == original["decision"]
    assert enforced["decision"] == "REVIEW_REQUIRED"
    assert not (tmp_path / "store").exists()


def test_identity_required_and_head_policy_rejected(tmp_path):
    root, _ = make_repo(tmp_path)
    assert review(None, str(root), policy_path="approval")["decision"] == "INCOMPLETE"
    policy = root / "policy.json"
    policy.write_text(
        '{"schema_version":"1.0","name":"hostile","mode":"audit","rules":[]}'
    )
    assert (
        review(str(root), str(root), policy_path=str(policy))["decision"]
        == "INCOMPLETE"
    )


def test_incomplete_has_priority_over_block_and_audit(tmp_path):
    root, _ = make_repo(
        tmp_path,
        WORKFLOW.replace(
            "permissions:\n  contents: write", "permissions: write-all"
        ).replace("    environment:", "    unknown: true\n    environment:"),
    )
    result = review(
        None,
        str(root),
        policy_path="approval",
        mode="audit",
        repository_id="demo/project",
        approvals_path=str(tmp_path / "store"),
        clock=lambda: NOW,
    )
    assert result["decision"] == "INCOMPLETE"


def test_unsupported_base_context_does_not_claim_resolved_findings(tmp_path):
    base, _ = make_repo(
        tmp_path,
        WORKFLOW.replace("    environment:", "    unknown: true\n    environment:"),
        "base",
    )
    head, _ = make_repo(
        tmp_path, WORKFLOW.replace("contents: write", "contents: read"), "head"
    )
    result = review(
        str(base),
        str(head),
        repository_id="demo/project",
        approvals_path=str(tmp_path / "store"),
        clock=lambda: NOW,
    )
    assert result["decision"] == "INCOMPLETE"
    assert result["summary"]["resolved_findings"] == 0
    assert all(item["status"] == "UNVERIFIED" for item in result["finding_changes"])
