"""Policies are explicitly selected trusted JSON, never discovered in HEAD."""

import json
import os
from importlib.resources import files
from pathlib import Path

from ..discovery import _open_directory, _read_file
from ..models import InputError
from ..permissions import SCOPE_LEVELS
from .schema import decode_bounded, validate_document

PREDEFINED = ("default", "strict", "development", "approval")


def validate_policy(policy: dict) -> dict:
    validate_document(policy, "policy_schema.json")
    seen = set()
    for rule in policy["rules"]:
        if rule["id"] in seen:
            raise InputError(
                "invalid_policy", "Policy rule identifiers must be unique."
            )
        seen.add(rule["id"])
        scoped = rule["type"] in {"sensitive_permission", "restrict_scope"}
        if scoped != ("scope" in rule and "access" in rule):
            raise InputError(
                "invalid_policy",
                "Scoped policy rules require exactly scope and access.",
            )
        if not scoped and ("scope" in rule or "access" in rule):
            raise InputError(
                "invalid_policy", "Unexpected scope configuration for this rule."
            )
        if scoped and (
            rule["scope"] not in SCOPE_LEVELS
            or rule["access"] not in SCOPE_LEVELS[rule["scope"]]
        ):
            raise InputError(
                "invalid_policy", "Unsupported scope or access combination."
            )
        if (rule["type"] == "sensitive_trigger") != ("trigger" in rule):
            raise InputError(
                "invalid_policy", "Trigger rules require exactly a trigger selector."
            )
    return policy


def load_policy(path: str | None = None, *, head: str | None = None) -> dict:
    if path is None or path in PREDEFINED:
        return validate_policy(
            json.loads(
                files("hubgrard.data")
                .joinpath((path or "default") + "_policy.json")
                .read_text()
            )
        )
    fd = None
    try:
        target = Path(path)
        fd = _open_directory(target.parent)
        if head and Path(os.path.abspath(target)).is_relative_to(
            Path(os.path.abspath(head))
        ):
            raise InputError(
                "untrusted_policy",
                "Comparison policy must be outside the proposed HEAD repository.",
            )
        if os.stat(target.name, dir_fd=fd, follow_symlinks=False).st_size > 65536:
            raise InputError("policy_limit", "Policy exceeds the 64 KiB limit.")
        content = _read_file(fd, target.name)
        return validate_policy(decode_bounded(content))
    except (OSError, ValueError):
        raise InputError(
            "policy_read_error",
            "Policy must be an accessible regular JSON file without symlink components.",
        ) from None
    finally:
        if fd is not None:
            os.close(fd)
