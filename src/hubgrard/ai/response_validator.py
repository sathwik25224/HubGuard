"""Reject arbitrary model prose; render only context-approved trusted sentences."""

import json
from typing import Any, NoReturn

from .fallback import EXPLANATIONS


class InvalidResponse(ValueError):
    pass


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidResponse("Duplicate response key.")
        result[key] = value
    return result


def reject_constant(value: str) -> NoReturn:
    raise InvalidResponse("Invalid constant.")


def decode_json(raw: bytes | str) -> Any:
    try:
        return json.loads(
            raw, object_pairs_hook=unique_object, parse_constant=reject_constant
        )
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise InvalidResponse("Invalid structured response.") from exc


def validate_response(raw: str, allowed_ids: list[str], max_bytes: int) -> list[str]:
    try:
        if len(raw.encode("utf-8")) > max_bytes:
            raise InvalidResponse("Response exceeds limit.")
        data = decode_json(raw)
        if not isinstance(data, dict) or set(data) != {"explanation_ids"}:
            raise InvalidResponse("Unexpected response schema.")
        ids = data["explanation_ids"]
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= len(allowed_ids)
            or any(not isinstance(k, str) or k not in allowed_ids for k in ids)
            or len(set(ids)) != len(ids)
        ):
            raise InvalidResponse("Unexpected explanation selection.")
        return [EXPLANATIONS[k] for k in ids]
    except UnicodeError:
        raise InvalidResponse("Invalid response encoding.") from None
