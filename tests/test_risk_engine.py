from test_permission_diff import yaml
from test_policy_engine import run


def test_sensitive_write_priority_and_independent_confidence(tmp_path):
    result = run(
        tmp_path, yaml("{contents: read}"), yaml("{contents: write, id-token: write}")
    )
    for scope in ("contents", "id-token"):
        row = next(c for c in result["permission_changes"] if c["scope"] == scope)
        assert row["severity"] == "HIGH"
        assert row["policy_action"] == "REVIEW"
        assert row["confidence"] in {"high", "medium", "low", "unknown"}
    assert "cloud" in next(
        p["reason"] for p in result["policy_results"] if p["scope"] == "id-token"
    )


def test_broad_critical_and_reduction_improvement(tmp_path):
    result = run(tmp_path, yaml("{contents: read}"), yaml("write-all"))
    assert any(c["severity"] == "CRITICAL" for c in result["permission_changes"])
    from hubgrard.reporting.comparison_report import review

    reduced = review(str(tmp_path / "head"), str(tmp_path / "base"))
    assert reduced["summary"]["permission_reductions"] > 0
    assert reduced["summary"]["permission_increases"] == 0
    assert all(c["severity"] == "INFORMATIONAL" for c in reduced["permission_changes"])
