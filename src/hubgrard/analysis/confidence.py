"""Qualitative confidence is separate from Day 1 finding severity."""

from ..models import Evidence

LOW_REASONS = frozenset(
    (
        "arbitrary_shell",
        "unsupported_action_or_version",
        "reusable_workflow",
        "custom_authentication",
        "dynamic_configuration",
        "environment_configuration",
        "unsupported_job_configuration",
        "unsupported_workflow_configuration",
    )
)


def classify(evidence: list[Evidence], unresolved: list[str]) -> str:
    if not evidence:
        return "unknown"
    if LOW_REASONS.intersection(unresolved):
        return "low"
    if unresolved or any(not e.conditions_satisfied for e in evidence):
        return "medium" if any(e.supported for e in evidence) else "unknown"
    return "high"
