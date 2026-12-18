"""Diff resolved declarations; unknown is never converted to none."""

from ..analysis.permission_mapper import LEVEL_ORDER
from ..permissions import SCOPE_LEVELS
from .workflow_matcher import index_jobs


def classify(before: str | None, after: str | None) -> str:
    if before == "unknown" and after == "write":
        return "UNKNOWN_TO_EXPLICIT_WRITE"
    if "unknown" in (before, after):
        return "PERMISSION_UNKNOWN"
    if before is None:
        return "PERMISSION_ADDED"
    if after is None:
        return "PERMISSION_REMOVED"
    if before == after:
        return "PERMISSION_UNCHANGED"
    return (
        "PERMISSION_INCREASED"
        if LEVEL_ORDER[after] > LEVEL_ORDER[before]
        else "PERMISSION_REDUCED"
    )


def permission_changes(base: dict, head: dict) -> list[dict]:
    old, new = index_jobs(base), index_jobs(head)
    result = []
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        scopes = set(a["permissions"] if a else ()) | set(b["permissions"] if b else ())
        if "*" in scopes and len(scopes) > 1:
            scopes.remove("*")
            scopes.update(SCOPE_LEVELS)
        for scope in sorted(scopes):
            before = a["permissions"].get(scope, "unknown") if a else None
            after = b["permissions"].get(scope, "unknown") if b else None
            result.append(
                {
                    "workflow": key[0],
                    "job_id": key[1],
                    "scope": scope,
                    "previous_access": before,
                    "current_access": after,
                    "change_type": classify(before, after),
                }
            )
        if a and b and a["permission_source"] != b["permission_source"]:
            result.append(
                {
                    "workflow": key[0],
                    "job_id": key[1],
                    "scope": "*",
                    "previous_access": a["permission_source"],
                    "current_access": b["permission_source"],
                    "change_type": "PERMISSION_SOURCE_CHANGED",
                }
            )
    return result
