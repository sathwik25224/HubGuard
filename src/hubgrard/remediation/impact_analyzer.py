"""Explain the consequences of candidate reductions without approving them."""

import json
from importlib.resources import files

from ..analysis.permission_mapper import LEVEL_ORDER
from ..models import JobContext, JobReport, Recommendation

VALIDATION = (
    "Review every proposed permission and unresolved dependency.",
    "Test in an isolated development branch with representative triggers and inputs.",
    "Confirm expected behavior before merging; review future added steps separately.",
)


def impact(job: JobReport, context: JobContext, recommendation: Recommendation) -> dict:
    removed = []
    # Only a bounded candidate set can describe removal of unobserved scopes.
    if context.confidence == "high" and job.assessment == "complete":
        for row in recommendation.permission_analysis:
            if (
                LEVEL_ORDER.get(row.declared_level, -1)
                > LEVEL_ORDER.get(row.candidate_level, -1)
                >= 0
            ):
                removed.append(
                    {
                        "scope": row.scope,
                        "from": row.declared_level,
                        "to": row.candidate_level,
                    }
                )
    descriptions = json.loads(
        files("hubgrard.data").joinpath("permission_descriptions.json").read_text()
    )["descriptions"]
    exposure = [descriptions.get(f.scope, descriptions["*"]) for f in job.findings]
    return {
        "current_security_exposure": exposure
        or ["No Day 1 rule findings; runtime access remains unknown."],
        "proposed_permission_changes": recommendation.candidate_permissions,
        "permissions_being_removed": removed,
        "operations_potentially_affected": [
            "Repository writes, releases, publishing and future steps may fail after reductions."
        ]
        if removed
        else ["Unknown operations require manual investigation."],
        "confidence": context.confidence,
        "unresolved_dependencies": context.unresolved,
        "manual_verification": list(VALIDATION),
        "rollback": "If a reviewed change breaks expected behavior, revert that permission change through normal code review. Hubgrard applies nothing.",
    }
