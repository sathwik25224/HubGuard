"""Evaluate trusted policy with explicit budgets and deterministic ordering."""

from ..comparison.workflow_matcher import index_jobs
from ..models import InputError
from .approval_rules import RULES, match
from .evaluator import evaluate_rule
from .loader import validate_policy

MAX_POLICY_RESULTS = 10000


def evaluate_policy(
    policy: dict,
    base: dict,
    head: dict,
    changes: dict,
    *,
    approvals: dict | None = None,
) -> list[dict]:
    validate_policy(policy)
    if approvals is None and any(
        r["enabled"] and r["type"] in RULES for r in policy["rules"]
    ):
        raise InputError(
            "approval_required",
            "Approval policy requires an explicit repository identity and trusted store.",
        )
    assessments = {
        (r["workflow"], r["job_id"]): r for r in (approvals or {}).get("results", [])
    }
    old, new = index_jobs(base), index_jobs(head)
    context_jobs = {(c["workflow"], c["job_id"]) for c in changes["trigger_changes"]}
    unknown_jobs = {
        (c["workflow"], c["job_id"])
        for c in changes["permission_changes"]
        if c["change_type"] in {"PERMISSION_UNKNOWN", "UNKNOWN_TO_EXPLICIT_WRITE"}
    }
    ordered_jobs = sorted(new.items())
    results = []
    for rule in policy["rules"]:
        matches = []
        if rule["enabled"]:
            for key, job in ordered_jobs:
                matched, scope, reason = (
                    match(rule["type"], assessments.get(key))
                    if rule["type"] in RULES
                    else evaluate_rule(
                        rule,
                        old.get(key),
                        job,
                        key in context_jobs,
                        key in unknown_jobs,
                        policy["mode"] != "new_changes",
                    )
                )
                if matched:
                    matches.append(
                        {
                            "rule_id": rule["id"],
                            "rule_name": rule["name"],
                            "workflow": key[0],
                            "job_id": key[1],
                            "scope": scope,
                            "status": "VIOLATED",
                            "severity": rule["severity"].upper(),
                            "action": rule["action"].upper(),
                            "reason": reason,
                        }
                    )
                    if len(results) + len(matches) > MAX_POLICY_RESULTS:
                        raise InputError(
                            "policy_result_limit",
                            "Policy results exceed the 10,000 item limit; evaluation is incomplete.",
                        )
        results.extend(
            matches
            or [
                {
                    "rule_id": rule["id"],
                    "rule_name": rule["name"],
                    "workflow": None,
                    "job_id": None,
                    "scope": None,
                    "status": "PASSED" if rule["enabled"] else "DISABLED",
                    "severity": rule["severity"].upper(),
                    "action": rule["action"].upper(),
                    "reason": "No matching policy violation."
                    if rule["enabled"]
                    else "Rule disabled by the explicitly selected trusted policy.",
                }
            ]
        )
        if len(results) > MAX_POLICY_RESULTS:
            raise InputError(
                "policy_result_limit",
                "Policy results exceed the 10,000 item limit; evaluation is incomplete.",
            )
    return results
