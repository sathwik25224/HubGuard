"""Prioritize declaration changes separately from evidence confidence and policy."""

from ..comparison.workflow_matcher import index_jobs
from .risk_explainer import REASONS
from .severity import ACTIONS, SEVERITIES, highest


def prioritize(changes: list[dict], head: dict, policies: list[dict]) -> list[dict]:
    jobs = index_jobs(head)
    by_job = {}
    for item in policies:
        if item["status"] == "VIOLATED":
            by_job.setdefault((item["workflow"], item["job_id"]), []).append(item)
    result = []
    for change in changes:
        key = (change["workflow"], change["job_id"])
        job = jobs.get(key)
        new_write = change["current_access"] == "write" and change["change_type"] in {
            "PERMISSION_INCREASED",
            "PERMISSION_ADDED",
            "UNKNOWN_TO_EXPLICIT_WRITE",
        }
        severity = (
            "HIGH"
            if new_write and change["scope"] in {"contents", "packages", "id-token"}
            else "MEDIUM"
            if new_write
            or change["change_type"]
            in {"PERMISSION_UNKNOWN", "UNKNOWN_TO_EXPLICIT_WRITE"}
            else "INFORMATIONAL"
        )
        matching = [
            r for r in by_job.get(key, ()) if r["scope"] in (None, "*", change["scope"])
        ]
        result.append(
            dict(
                change,
                severity=highest(
                    [severity, *(r["severity"] for r in matching)], SEVERITIES
                ),
                policy_action=highest([r["action"] for r in matching], ACTIONS),
                confidence=job["recommendation_confidence"] if job else "unknown",
                reason=REASONS[change["change_type"]],
            )
        )
    return result
