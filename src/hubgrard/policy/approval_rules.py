"""Approval predicates supplement existing mandatory policy rules."""

RULES = (
    "require_sensitive_job_approval",
    "require_reapproval_on_context_change",
    "require_reapproval_on_permission_change",
    "reject_expired_approval",
    "reject_revoked_approval",
    "require_review_on_action_change",
    "require_review_on_environment_change",
    "require_review_on_script_change",
)


def match(kind: str, assessment: dict | None) -> tuple[bool, None, str]:
    if assessment is None:
        return False, None, "No applicable approval requirement."
    reasons = assessment["reasons"]
    categories = {c["category"] for c in assessment["changes"]}
    matched = {
        "require_sensitive_job_approval": assessment["sensitive"]
        and assessment["status"] != "VALID",
        "require_reapproval_on_context_change": "CONTEXT_CHANGED" in reasons,
        "require_reapproval_on_permission_change": "PERMISSION_CHANGED" in reasons,
        "reject_expired_approval": "EXPIRED" in reasons,
        "reject_revoked_approval": "REVOKED" in reasons,
        "require_review_on_action_change": any(
            c.startswith("ACTION_") for c in categories
        ),
        "require_review_on_environment_change": "ENVIRONMENT_CHANGED" in categories,
        "require_review_on_script_change": "SCRIPT_CHANGED" in categories,
    }[kind]
    return (
        matched,
        None,
        "The explicit approval policy requires human review of this approval state or context change.",
    )
