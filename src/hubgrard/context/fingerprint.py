"""Domain-separated SHA-256 fingerprints are comparisons, not authentication."""

import hashlib

from .canonicalizer import VERSION, serialize


def digest(component: str, value: object) -> str:
    return hashlib.sha256(
        serialize(["hubgrard-context", VERSION, component, value])
    ).hexdigest()


def combined(context: dict) -> str:
    return digest(
        "combined",
        {
            key: value
            for key, value in context.items()
            if key
            not in {"context_fingerprint", "source_location", "dependency_manifest"}
        },
    )
