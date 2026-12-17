"""Deterministic comparisons; unknown operations never justify permission removal."""

from ..analysis.permission_mapper import LEVEL_ORDER, map_permissions
from ..models import JobContext, JobReport, PermissionAdvice, Recommendation

ASSUMPTIONS = (
    "Static inference only; runtime grants, repository policies and runner state are unknown.",
    "Documented action behavior and inputs must be reviewed before changing permissions.",
    "Absence of observed use does not prove a permission is unnecessary.",
)


def recommend(job: JobReport, context: JobContext) -> Recommendation:
    candidates = map_permissions(context.evidence)
    known = job.assessment == "complete" and all(p.supported for p in job.permissions)
    bounded = context.confidence == "high" and known
    rows = []
    for permission in job.permissions:
        wanted = candidates.get(permission.scope)
        if wanted is not None:
            status = "REQUIRED_BY_RULE"
        elif bounded and permission.declared_level != "none":
            status = "POTENTIALLY_EXCESSIVE"
        elif not bounded:
            status = "INSUFFICIENT_EVIDENCE"
        else:
            status = "NO_CHANGE_RECOMMENDED"
        if (
            wanted
            and bounded
            and LEVEL_ORDER.get(permission.declared_level, -1) > LEVEL_ORDER[wanted]
        ):
            status = "POTENTIALLY_EXCESSIVE"
        rows.append(
            PermissionAdvice(
                permission.scope,
                permission.declared_level,
                wanted or ("none" if bounded else None),
                status,
            )
        )
    insufficient = any(
        LEVEL_ORDER.get(p.declared_level, -1)
        < LEVEL_ORDER.get(candidates.get(p.scope, "none"), 0)
        for p in job.permissions
    )
    excess = any(row.status == "POTENTIALLY_EXCESSIVE" for row in rows)
    eligible = bounded and context.checkout_only and not insufficient and excess
    if not known:
        status, reason = (
            "INSUFFICIENT_EVIDENCE",
            "Resolve unknown defaults or unsupported declarations before proposing changes.",
        )
    elif not bounded:
        status, reason = (
            "MANUAL_REVIEW",
            "Unresolved operations prevent a complete permission recommendation.",
        )
    elif insufficient:
        status, reason = (
            "REQUIRED_BY_RULE",
            "A documented candidate permission is missing. Investigate; automatic permission increases are prohibited.",
        )
    elif excess:
        status, reason = (
            "POTENTIALLY_EXCESSIVE",
            "The declared access exceeds the documented candidates. Review a narrower job-level block.",
        )
    else:
        status, reason = (
            "NO_CHANGE_RECOMMENDED",
            "Declared permissions match the documented candidates; this is not a runtime safety guarantee.",
        )
    return Recommendation(
        status,
        candidates,
        rows,
        reason,
        ASSUMPTIONS,
        not bounded or insufficient or (excess and not context.checkout_only),
        eligible,
    )
