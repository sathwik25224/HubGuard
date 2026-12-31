"""Bounded JSON decoding and closed, packaged JSON Schema validation."""

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from ..models import InputError


def object_pairs(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("invalid_json", "Duplicate JSON keys are unsupported.")
        result[key] = value
    return result


def bad_constant(value: str):
    raise InputError("invalid_json", "Nonfinite JSON numbers are unsupported.")


def decode_bounded(raw: bytes, max_bytes: int = 65536, max_depth: int = 16) -> Any:
    if len(raw) > max_bytes:
        raise InputError("json_limit", "JSON input exceeds its byte limit.")
    try:
        text = raw.decode("utf-8")
        depth = 0
        quoted = escaped = False
        for char in text:
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char in "[{":
                depth += 1
                if depth > max_depth:
                    raise InputError(
                        "json_limit", "JSON input exceeds its nesting limit."
                    )
            elif char in "]}":
                depth -= 1
        return json.loads(
            text, object_pairs_hook=object_pairs, parse_constant=bad_constant
        )
    except (ValueError, UnicodeError, RecursionError):
        raise InputError(
            "invalid_json", "Input must be supported, well-formed JSON."
        ) from None


@lru_cache(maxsize=8)
def validator(name: str) -> Draft202012Validator:
    if name not in {
        "policy_schema.json",
        "snapshot_schema.json",
        "review_schema.json",
        "context_schema.json",
        "security_snapshot_schema.json",
        "approval_schema.json",
        "approval_transaction_schema.json",
        "approval_review_schema.json",
        "dependency_manifest_schema.json",
        "exposure_schema.json",
        "history_schema.json",
        "observations-v1.json",
        "observation-trust-v1.json",
    }:
        raise InputError("invalid_schema", "Unsupported schema.")
    schema = json.loads(files("hubgrard.data").joinpath(name).read_text())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def validate_document(data: dict, schema: str) -> None:
    try:
        validator(schema).validate(data)
    except (ValidationError, TypeError, RecursionError):
        raise InputError(
            "invalid_schema", "Document does not match the supported schema."
        ) from None
