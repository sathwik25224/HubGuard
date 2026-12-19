"""Classify component changes without exposing source values."""

from collections import Counter

CATEGORIES = {
    "permissions": "PERMISSION_CHANGED",
    "triggers": "TRIGGER_CHANGED",
    "scripts": "SCRIPT_CHANGED",
    "runner": "RUNNER_CHANGED",
    "environment": "ENVIRONMENT_CHANGED",
    "conditions": "CONDITION_CHANGED",
    "defaults": "WORKFLOW_DEFAULT_CHANGED",
    "authentication": "AUTHENTICATION_CONTEXT_CHANGED",
    "reusable": "REUSABLE_WORKFLOW_CHANGED",
    "dependencies": "JOB_DEPENDENCY_CHANGED",
    "other": "OTHER_CONTEXT_CHANGED",
    "steps": "OTHER_CONTEXT_CHANGED",
    "inputs": "ACTION_INPUT_CHANGED",
    "actions": "ACTION_REFERENCE_CHANGED",
}


def detect(before: dict, after: dict) -> list[dict]:
    if (
        before["analysis_status"] != "complete"
        or after["analysis_status"] != "complete"
    ):
        return []
    changed = [
        key
        for key in sorted(before["components"])
        if before["components"][key] != after["components"][key]
    ]
    affected = sorted(
        scope
        for scope in set(before["permissions"]) | set(after["permissions"])
        if "write"
        in {before["permissions"].get(scope), after["permissions"].get(scope)}
    )
    results = []

    def add(category, component):
        if any(
            row["category"] == category and row["component"] == component
            for row in results
        ):
            return
        results.append(
            {
                "category": category,
                "workflow": after["workflow"],
                "job_id": after["job_id"],
                "before_actions": [s for s in before["steps"] if s["kind"] == "action"]
                if component == "actions"
                else [],
                "after_actions": [s for s in after["steps"] if s["kind"] == "action"]
                if component == "actions"
                else [],
                "component": component,
                "before_digest": before["components"][component],
                "after_digest": after["components"][component],
                "affected_permissions": affected,
                "review_required": True,
                "reason": "Reviewed configuration changed; reassess the affected declared capabilities.",
                "limitation": "This difference does not prove execution, exploitation or actual token use.",
            }
        )

    for component in changed:
        add(CATEGORIES[component], component)
    old = [s for s in before["steps"] if s["kind"] == "action"]
    new = [s for s in after["steps"] if s["kind"] == "action"]

    def identities(steps):
        return [s["action"] or s["reference_digest"] for s in steps]

    old_ids, new_ids = identities(old), identities(new)
    if Counter(new_ids) - Counter(old_ids):
        add("ACTION_ADDED", "actions")
    if Counter(old_ids) - Counter(new_ids):
        add("ACTION_REMOVED", "actions")
    if Counter(old_ids) == Counter(new_ids) and old_ids != new_ids:
        add("ACTION_ORDER_CHANGED", "actions")
    for previous, current in zip(old, new, strict=False):
        if (
            previous["action"] == current["action"]
            and previous["version"] != current["version"]
        ):
            add("ACTION_VERSION_CHANGED", "actions")
    return results
