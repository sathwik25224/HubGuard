"""Build a new allowlisted object: never serialize a workflow or a job model."""

from ..analysis.evidence_extractor import OPERATIONS
from ..models import JobContext, JobReport, Recommendation
from ..permissions import SCOPE_LEVELS

STATUSES = frozenset(
    (
        "REQUIRED_BY_RULE",
        "POTENTIALLY_EXCESSIVE",
        "INSUFFICIENT_EVIDENCE",
        "MANUAL_REVIEW",
        "NO_CHANGE_RECOMMENDED",
    )
)


def sanitize(
    job: JobReport, context: JobContext, recommendation: Recommendation
) -> dict:
    return {
        "rule_ids": sorted(
            {
                f.rule_id
                for f in job.findings
                if f.rule_id in {"PG001", "PG002", "PG003"}
            }
        ),
        "operations": sorted(set(context.operations).intersection(OPERATIONS)),
        "declared_permissions": {
            p.scope: p.declared_level
            for p in job.permissions
            if p.scope in SCOPE_LEVELS and p.declared_level in SCOPE_LEVELS[p.scope]
        },
        "candidate_permissions": {
            s: level
            for s, level in recommendation.candidate_permissions.items()
            if s in SCOPE_LEVELS and level in SCOPE_LEVELS[s]
        },
        "confidence": context.confidence
        if context.confidence in {"high", "medium", "low", "unknown"}
        else "unknown",
        "manual_review": recommendation.manual_review_required is True,
        "recommendation_status": recommendation.status
        if recommendation.status in STATUSES
        else "MANUAL_REVIEW",
        "oidc_write": any(
            p.scope == "id-token" and p.declared_level == "write"
            for p in job.permissions
        ),
    }
