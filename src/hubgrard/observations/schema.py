"""Strict native evidence validation; no arbitrary labels or payload fields."""

import json
import re
from datetime import datetime

from ..models import InputError
from ..permissions import SCOPE_LEVELS
from ..policy.schema import validate_document

MAX_RECORDS = 1000
MAX_IMPORTS = 8
MAX_RECORD_BYTES = 8192
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}\Z")
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
LABEL = re.compile(r"[A-Za-z0-9_.+-]{1,80}\Z")


def timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value
    ):
        raise InputError(
            "invalid_time", "Time must be a valid UTC timestamp in seconds."
        )
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise InputError(
            "invalid_time", "Time must be a valid UTC timestamp in seconds."
        ) from None


def validate_record(value: dict) -> None:
    if len(json.dumps(value, ensure_ascii=True).encode()) > MAX_RECORD_BYTES:
        raise InputError("record_limit", "Observation exceeds the 8 KiB record limit.")
    validate_document(
        {"schema_version": "1.0", "records": [value]}, "observations-v1.json"
    )
    timestamp(value["completed_at"])
    if any(
        level not in SCOPE_LEVELS[scope] for scope, level in value["scopes"].items()
    ):
        raise InputError(
            "invalid_level", "Unsupported scope-specific observation level."
        )
    skipped = value["outcome"] == "skipped"
    if skipped != (value["coverage"] == "skipped") or (skipped and value["scopes"]):
        raise InputError(
            "invalid_coverage", "Skipped jobs cannot assert scope observations."
        )
    if value["coverage"] == "none" and value["scopes"]:
        raise InputError(
            "invalid_coverage", "Missing coverage cannot assert scope observations."
        )
    if (
        value["evidence_kind"] == "reported_recommendation"
        and value["coverage"] == "complete"
    ):
        raise InputError(
            "invalid_coverage",
            "Recommendations cannot establish complete measurement coverage.",
        )
