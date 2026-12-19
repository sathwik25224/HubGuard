"""Approval identities and state vocabulary."""

STATES = (
    "VALID",
    "EXPIRED",
    "REVOKED",
    "CONTEXT_CHANGED",
    "PERMISSION_CHANGED",
    "UNAPPROVED",
    "REMOVED",
    "INVALID_RECORD",
    "INCOMPLETE",
)


def binding(data: dict) -> tuple[str, str, str]:
    return data["repository_id"], data["workflow"], data["job_id"]
