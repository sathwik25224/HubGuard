"""Reveal which context changed, never reveal private context values."""

from .snapshot import Snapshot
from .workflow_matcher import index_jobs


def trigger_changes(base: Snapshot, head: Snapshot) -> list[dict]:
    old, new = index_jobs(base.data), index_jobs(head.data)
    result = []
    for key in sorted(base.contexts.keys() & head.contexts.keys()):
        a, b = base.contexts[key], head.contexts[key]
        changed = [field for field in sorted(a) if a[field] != b[field]]
        if changed:
            sensitive = any(
                level == "write" for level in new[key]["permissions"].values()
            )
            result.append(
                {
                    "workflow": key[0],
                    "job_id": key[1],
                    "changed_fields": changed,
                    "previous_triggers": old[key]["triggers"],
                    "current_triggers": new[key]["triggers"],
                    "sensitive_access_present": sensitive,
                    "reason": "Execution configuration changed; review its interaction with declared access. This is not proof of exploitation.",
                }
            )
    return result
