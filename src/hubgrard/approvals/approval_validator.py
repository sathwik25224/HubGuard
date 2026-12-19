"""Validate all imported records, including duplicated binding fields."""

import unicodedata

from ..context.context_validator import validate_context
from ..models import InputError
from ..policy.schema import validate_document
from .approval_models import binding
from .expiration import parse_time


def validate_label(value: str) -> None:
    if not value.strip() or any(
        unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in value
    ):
        raise InputError(
            "invalid_label",
            "Reviewer labels and reasons must be nonempty printable text.",
        )


def validate_record(record: dict) -> None:
    validate_document(record, "approval_schema.json")
    context = record["context"]
    validate_context(context)
    if (
        context["analysis_status"] != "complete"
        or binding(record) != binding(context)
        or record["approved_permissions"] != context["permissions"]
        or record["context_fingerprint"] != context["context_fingerprint"]
        or record["component_fingerprints"] != context["components"]
        or parse_time(record["expires_at"]) <= parse_time(record["approved_at"])
    ):
        raise InputError(
            "invalid_record", "Approval context, identity or lifetime is inconsistent."
        )
    validate_label(record["reviewer"])
    validate_label(record["reason"])
