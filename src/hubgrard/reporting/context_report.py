"""Portable security snapshots extend, rather than replace, Day 3 snapshots."""

from ..approvals.approval_store import read_file
from ..approvals.expiration import parse_time, timestamp, utc_now
from ..comparison.snapshot import build_snapshot, validate_snapshot
from ..comparison.workflow_matcher import index_jobs
from ..context.context_validator import validate_context, validate_repository_id
from ..models import InputError
from ..policy.schema import decode_bounded, validate_document


def security_snapshot(
    path: str, repository_id: str, *, clock=utc_now, track_dependencies=False
) -> dict:
    validate_repository_id(repository_id)
    snapshot = build_snapshot(
        path, repository_id=repository_id, track_dependencies=track_dependencies
    )
    return envelope(snapshot, repository_id, clock=clock)


def envelope(snapshot, repository_id: str, *, clock=utc_now) -> dict:
    result = {
        "schema_version": "1.0",
        "report_type": "security_snapshot",
        "repository_id": repository_id,
        "created_at": timestamp(clock()),
        "analysis_status": "complete"
        if snapshot.data["analysis_status"] == "complete"
        and all(c["analysis_status"] == "complete" for c in snapshot.security_contexts)
        else "incomplete",
        "analysis": snapshot.data,
        "contexts": snapshot.security_contexts,
    }
    validate_security_snapshot(result)
    return result


def validate_security_snapshot(data: dict) -> None:
    validate_document(data, "security_snapshot_schema.json")
    validate_snapshot(data["analysis"])
    parse_time(data["created_at"])
    jobs, seen = index_jobs(data["analysis"]), set()
    for context in data["contexts"]:
        validate_context(context)
        key = context["workflow"], context["job_id"]
        if (
            key in seen
            or key not in jobs
            or context["repository_id"] != data["repository_id"]
            or context["permissions"] != jobs[key]["permissions"]
            or context["permission_source"] != jobs[key]["permission_source"]
        ):
            raise InputError(
                "invalid_snapshot", "Security snapshot bindings are inconsistent."
            )
        seen.add(key)
    complete = data["analysis"]["analysis_status"] == "complete" and all(
        c["analysis_status"] == "complete" for c in data["contexts"]
    )
    if seen != set(jobs) or (data["analysis_status"] == "complete") != complete:
        raise InputError(
            "invalid_snapshot", "Security snapshot completeness is inconsistent."
        )


def load_security_snapshot(path: str) -> dict:
    data = decode_bounded(read_file(path), 16 * 1024 * 1024, 40)
    validate_security_snapshot(data)
    return data
