"""Offline review orchestration: scans, comparison, policy and decision are separate."""

from dataclasses import asdict

from .. import __version__
from ..comparison.change_classifier import compare_snapshots
from ..comparison.snapshot import Snapshot, build_snapshot
from ..comparison.workflow_matcher import index_jobs
from ..models import LIMITATIONS, Diagnostic, InputError
from ..policy.decisions import decide
from ..policy.engine import evaluate_policy
from ..policy.loader import load_policy
from ..policy.schema import validate_document
from ..risk.risk_engine import prioritize


def empty_snapshot(complete: bool = True) -> Snapshot:
    return Snapshot(
        {
            "schema_version": "1.0",
            "report_type": "snapshot",
            "scanner_version": __version__,
            "catalog_version": "1.0",
            "analysis_status": "complete" if complete else "incomplete",
            "source_status": "no_workflows" if complete else "incomplete",
            "runtime_access": "unknown",
            "workflows": [],
            "diagnostics": [],
            "limitations": list(LIMITATIONS),
        }
    )


def review(
    base_path: str | None,
    head_path: str,
    *,
    policy_path: str | None = None,
    mode: str | None = None,
) -> dict:
    diagnostics = []
    snapshots = []
    for path in (base_path, head_path):
        try:
            snapshots.append(
                build_snapshot(path) if path is not None else empty_snapshot()
            )
        except InputError as exc:
            snapshots.append(empty_snapshot(False))
            diagnostics.append(asdict(Diagnostic(exc.code, exc.message)))
    base, head = snapshots
    diagnostics.extend(base.data["diagnostics"] + head.data["diagnostics"])
    changes = compare_snapshots(base, head)
    try:
        policy = load_policy(policy_path, head=head_path if base_path else None)
        if mode is not None:
            if mode not in {"new_changes", "full_repository", "audit"}:
                raise InputError("invalid_mode", "Unsupported review mode.")
            policy = dict(policy, mode=mode)
        elif base_path is None and policy["mode"] != "audit":
            policy = dict(policy, mode="full_repository")
        results = (
            evaluate_policy(policy, base.data, head.data, changes)
            if changes["analysis_status"] == "complete"
            else []
        )
    except InputError as exc:
        diagnostics.append(asdict(Diagnostic(exc.code, exc.message)))
        policy = {"name": "Invalid policy", "mode": "new_changes", "rules": []}
        results = []
    jobs = index_jobs(head.data)
    complete = changes["analysis_status"] == "complete" and not diagnostics
    warnings = any(j["unresolved"] for j in jobs.values())
    decision, reasons = decide(complete, results, policy["mode"] == "audit", warnings)
    violated = [r for r in results if r["status"] == "VIOLATED"]
    risk = prioritize(changes["permission_changes"], head.data, results)
    report = {
        "schema_version": "3.0",
        "report_type": "review",
        "tool": "Hubgrard",
        "scanner_version": __version__,
        "analysis_status": "complete" if complete else "incomplete",
        "decision": decision,
        "decision_reasons": reasons,
        "runtime_access": "unknown",
        "comparison_kind": "comparison" if base_path else "single_repository",
        "policy": {
            "name": policy["name"],
            "mode": policy["mode"],
            "enforced": policy["mode"] != "audit",
            "rules_evaluated": len(
                {r["rule_id"] for r in results if r["status"] != "DISABLED"}
            ),
            "rules_passed": sum(r["status"] == "PASSED" for r in results),
            "rules_violated": len({r["rule_id"] for r in violated}),
            "rules_requiring_review": len(
                {r["rule_id"] for r in violated if r["action"] == "REVIEW"}
            ),
        },
        "summary": {
            "workflows_analyzed": len(head.data["workflows"]),
            "jobs_analyzed": len(jobs),
            "new_findings": sum(
                f["status"] == "NEW" for f in changes["finding_changes"]
            ),
            "resolved_findings": sum(
                f["status"] == "RESOLVED" for f in changes["finding_changes"]
            ),
            "existing_findings": sum(
                f["status"] == "UNCHANGED" for f in changes["finding_changes"]
            ),
            "permission_increases": sum(
                c["change_type"] in {"PERMISSION_INCREASED", "PERMISSION_ADDED"}
                and c["current_access"] in {"read", "write"}
                for c in risk
            ),
            "permission_reductions": sum(
                c["change_type"] == "PERMISSION_REDUCED"
                or c["change_type"] == "PERMISSION_REMOVED"
                and c["previous_access"] in {"read", "write"}
                for c in risk
            ),
            "policy_violations": len(violated),
            "manual_reviews": sum(r["action"] == "REVIEW" for r in violated),
        },
        "base": base.data,
        "head": head.data,
        **{k: v for k, v in changes.items() if k != "analysis_status"},
        "permission_changes": risk,
        "policy_results": results,
        "recommendations": [
            {
                "workflow": key[0],
                "job_id": key[1],
                "confidence": job["recommendation_confidence"],
                "recommendation": job["recommendation"],
                "impact_analysis": job["impact_analysis"],
            }
            for key, job in sorted(jobs.items())
        ],
        "limitations": list(LIMITATIONS)
        + [
            "Static review is not authenticated approval or tamper-proof evidence.",
            "Renames are additions/removals. Unknown operations and repository defaults require investigation.",
            "Context values are compared privately; branch filters, runner and environment values are not disclosed.",
        ],
        "diagnostics": diagnostics,
    }
    validate_document(report, "review_schema.json")
    return report
