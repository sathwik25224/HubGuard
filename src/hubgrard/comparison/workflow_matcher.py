"""Exact path/job matching. Renames are intentionally additions and removals."""


def index_jobs(snapshot: dict) -> dict[tuple[str, str], dict]:
    return {
        (w["path"], j["job_id"]): j for w in snapshot["workflows"] for j in w["jobs"]
    }


def structure_changes(base: dict, head: dict) -> list[dict]:
    changes = []
    old_paths = {w["path"] for w in base["workflows"]}
    new_paths = {w["path"] for w in head["workflows"]}
    for path in sorted(old_paths ^ new_paths):
        changes.append(
            {
                "workflow": path,
                "job_id": None,
                "change_type": "WORKFLOW_ADDED"
                if path in new_paths
                else "WORKFLOW_REMOVED",
            }
        )
    old, new = index_jobs(base), index_jobs(head)
    for path, job in sorted(old.keys() ^ new.keys()):
        changes.append(
            {
                "workflow": path,
                "job_id": job,
                "change_type": "JOB_ADDED" if (path, job) in new else "JOB_REMOVED",
            }
        )
    return changes
