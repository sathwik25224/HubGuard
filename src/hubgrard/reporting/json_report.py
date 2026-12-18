"""Machine-readable review reports use a distinct schema and deterministic order."""

import json

from ..policy.schema import validate_document


def render_review_json(report: dict) -> str:
    validate_document(report, "review_schema.json")
    return (
        json.dumps(report, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False)
        + "\n"
    )
