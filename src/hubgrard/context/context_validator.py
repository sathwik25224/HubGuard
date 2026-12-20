"""Validate schemas and bindings without trusting imported digest metadata."""

import re

from ..models import InputError
from ..permissions import SCOPE_LEVELS
from ..policy.schema import validate_document
from .context_models import COMPONENTS
from .extractor import ACTION
from .fingerprint import combined


def validate_repository_id(value: str) -> str:
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", value
    ):
        raise InputError(
            "repository_id",
            "Use an explicit owner/repository identity without wildcards.",
        )
    return value


def validate_context(data: dict) -> None:
    validate_document(data, "context_schema.json")
    tracked = "dependency_manifest" in data
    if tracked != (data["schema_version"] == "1.1"):
        raise InputError(
            "invalid_dependencies", "Dependency context version is inconsistent."
        )
    if tracked:
        from ..dependencies.manifest import validate

        manifest = data["dependency_manifest"]
        validate(manifest)
        if (
            manifest["workflow"],
            manifest["job_id"],
            manifest["affected_permissions"],
        ) != (
            data["workflow"],
            data["job_id"],
            sorted(s for s, v in data["permissions"].items() if v == "write"),
        ):
            raise InputError(
                "invalid_dependencies", "Dependency job binding is inconsistent."
            )
        if data["analysis_status"] == "complete" and (
            manifest["analysis_status"] != "complete"
            or data["components"].get("file_dependencies") != manifest["digest"]
        ):
            raise InputError(
                "invalid_dependencies",
                "Dependency evidence is incomplete or inconsistent.",
            )
    if data["authentication"]["oidc_requested"] != (
        data["permissions"].get("id-token") == "write"
    ):
        raise InputError(
            "invalid_context",
            "OIDC classification disagrees with the permission declaration.",
        )
    for scope, level in data["permissions"].items():
        if (
            scope not in SCOPE_LEVELS or level not in SCOPE_LEVELS[scope]
        ) and level != "unknown":
            raise InputError("invalid_context", "Unsupported permission binding.")
    if data["analysis_status"] == "incomplete":
        if (
            data["components"]
            or data["steps"]
            or data["context_fingerprint"]
            or not data["issues"]
        ):
            raise InputError("invalid_context", "Invalid incomplete context.")
        return
    if (
        set(data["components"])
        != set(COMPONENTS) | ({"file_dependencies"} if tracked else set())
        or data["issues"]
        or "unknown" in data["permissions"].values()
        or data["context_fingerprint"] != combined(data)
    ):
        raise InputError(
            "invalid_context", "Context fingerprint or component binding is invalid."
        )
    for index, step in enumerate(data["steps"]):
        if step["index"] != index or (
            (step["action"] is None) != (step["version"] is None)
        ):
            raise InputError("invalid_context", "Invalid ordered step metadata.")
        if step["action"] is not None and not ACTION.fullmatch(
            step["action"] + "@" + step["version"]
        ):
            raise InputError("invalid_context", "Unsupported action metadata.")
