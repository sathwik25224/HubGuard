"""Offline review orchestration: scans, comparison, policy and decision are separate."""

from dataclasses import asdict

from .. import __version__
from ..approvals.approval_models import STATES
from ..approvals.approval_store import ApprovalStore
from ..approvals.expiration import timestamp, utc_now
from ..comparison.change_classifier import compare_snapshots
from ..comparison.snapshot import Snapshot, build_snapshot
from ..comparison.workflow_matcher import index_jobs
from ..context.context_models import LIMITATIONS as CONTEXT_LIMITATIONS
from ..context.context_validator import validate_repository_id
from ..models import LIMITATIONS, Diagnostic, InputError
from ..policy.approval_rules import RULES
from ..policy.decisions import decide
from ..policy.engine import evaluate_policy
from ..policy.loader import load_policy
from ..policy.schema import validate_document
from ..risk.risk_engine import prioritize
from .approval_report import assess
from .context_report import envelope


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
    repository_id: str | None = None,
    approvals_path: str | None = None,
    require_approvals: bool = False,
    record_observations: bool = False,
    warning_days: int = 7,
    clock=utc_now,
) -> dict:
    diagnostics = []
    approval_review = None
    try:
        selected_policy = load_policy(
            policy_path, head=head_path if base_path else None
        )
        monitoring = bool(
            repository_id
            or approvals_path
            or require_approvals
            or record_observations
            or any(
                r["enabled"] and r["type"] in RULES for r in selected_policy["rules"]
            )
        )
    except InputError:
        monitoring = bool(
            repository_id or approvals_path or require_approvals or record_observations
        )
    valid_identity = False
    if monitoring:
        try:
            validate_repository_id(repository_id or "")
            valid_identity = True
        except InputError as exc:
            diagnostics.append(asdict(Diagnostic(exc.code, exc.message)))
    snapshots = []
    for path in (base_path, head_path):
        try:
            snapshots.append(
                build_snapshot(
                    path, repository_id=repository_id if valid_identity else None
                )
                if path is not None
                else empty_snapshot()
            )
        except InputError as exc:
            snapshots.append(empty_snapshot(False))
            diagnostics.append(asdict(Diagnostic(exc.code, exc.message)))
    base, head = snapshots
    diagnostics.extend(base.data["diagnostics"] + head.data["diagnostics"])
    if monitoring:
        for snapshot in (base, head):
            if any(
                c["analysis_status"] != "complete" for c in snapshot.security_contexts
            ):
                snapshot.data["analysis_status"] = "incomplete"
    changes = compare_snapshots(base, head)
    if monitoring:
        try:
            if not valid_identity:
                raise InputError(
                    "repository_id", "Approval verification requires --repo-id."
                )
            secured = envelope(head, repository_id, clock=clock)
            if changes["analysis_status"] != "complete":
                # Do not infer removals or valid approvals from a partial comparison.
                secured["analysis"]["analysis_status"] = "incomplete"
                secured["analysis_status"] = "incomplete"
            approval_review = assess(
                secured,
                ApprovalStore(
                    approvals_path, targets=[p for p in (base_path, head_path) if p]
                ),
                warning_days=warning_days,
                clock=clock,
                record_observations=record_observations,
            )
            if approval_review["analysis_status"] != "complete":
                diagnostics.append(
                    asdict(
                        Diagnostic(
                            "incomplete_context",
                            "Approval context extraction is incomplete.",
                        )
                    )
                )
        except InputError as exc:
            diagnostics.append(asdict(Diagnostic(exc.code, exc.message)))
            approval_review = {
                "repository_id": repository_id if valid_identity else "unknown/unknown",
                "evaluated_at": timestamp(clock()),
                "analysis_status": "incomplete",
                "warning_days": max(0, min(warning_days, 3650)),
                "summary": {
                    name: int(
                        name
                        == (
                            "INVALID_RECORD"
                            if exc.code
                            in {
                                "invalid_store",
                                "invalid_record",
                                "invalid_schema",
                                "invalid_json",
                            }
                            else "INCOMPLETE"
                        )
                    )
                    for name in STATES
                },
                "results": [],
                "history": [],
                "limitations": CONTEXT_LIMITATIONS,
            }
    try:
        policy = load_policy(policy_path, head=head_path if base_path else None)
        if mode is not None:
            if mode not in {"new_changes", "full_repository", "audit"}:
                raise InputError("invalid_mode", "Unsupported review mode.")
            policy = dict(policy, mode=mode)
        elif base_path is None and policy["mode"] != "audit":
            policy = dict(policy, mode="full_repository")
        if require_approvals and not any(
            r["enabled"] and r["type"] == "require_sensitive_job_approval"
            for r in policy["rules"]
        ):
            policy = dict(
                policy,
                rules=policy["rules"]
                + [
                    {
                        "id": "HG-CLI-APPROVAL",
                        "name": "Explicit CLI approval requirement",
                        "type": "require_sensitive_job_approval",
                        "enabled": True,
                        "severity": "medium",
                        "action": "review",
                    }
                ],
            )
        results = (
            evaluate_policy(
                policy, base.data, head.data, changes, approvals=approval_review
            )
            if changes["analysis_status"] == "complete" and not diagnostics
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
    if monitoring:
        report.update(schema_version="4.0", approval_review=approval_review)
        report["limitations"].extend(CONTEXT_LIMITATIONS)
    validate_document(
        report, "approval_review_schema.json" if monitoring else "review_schema.json"
    )
    return report
