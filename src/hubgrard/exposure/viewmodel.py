"""Bounded presentation projection; full evidence stays in JSON."""

MAX_DISPLAY_JOBS = 100
MAX_JOB_ROWS = 100
MAX_CHANGE_ROWS = 200


def project(data):
    jobs = []
    for job in data["jobs"][:MAX_DISPLAY_JOBS]:
        ordered = sorted(
            job["grants"], key=lambda g: (g["level"] == "none", g["scope"])
        )
        steps = job["steps"] or [None]
        rows = []
        for step in steps:
            for grant in ordered:
                if len(rows) >= MAX_JOB_ROWS:
                    break
                rows.append({"step": step, "grant": grant})
            if len(rows) >= MAX_JOB_ROWS:
                break
        jobs.append(
            dict(
                job,
                rows=rows,
                omitted_rows=len(steps) * len(ordered) - len(rows),
                active_grants=[g for g in ordered if g["level"] in ("read", "write")],
                resources=[g for g in ordered if g["resource"] is not None],
            )
        )
    visible_ids = {j["id"] for j in jobs}
    return {
        "jobs": jobs,
        "summary": data["summary"],
        "omitted_jobs": len(data["jobs"]) - len(jobs),
        "changes": [
            dict(
                c,
                job_anchor=c["job_anchor"] if c["job_anchor"] in visible_ids else None,
            )
            for c in data["changes"][:MAX_CHANGE_ROWS]
        ],
        "omitted_changes": max(0, len(data["changes"]) - MAX_CHANGE_ROWS),
        "analysis_status": data["analysis_status"],
        "source_status": data["source_status"],
        "comparison_status": data["comparison_status"],
        "runtime_evidence": data["runtime_evidence"],
    }
