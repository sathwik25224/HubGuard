"""Closed security-context vocabulary."""

COMPONENTS = (
    "permissions",
    "triggers",
    "actions",
    "scripts",
    "inputs",
    "runner",
    "environment",
    "conditions",
    "defaults",
    "authentication",
    "reusable",
    "dependencies",
    "steps",
    "other",
)
LIMITATIONS = [
    "Fingerprints detect configuration differences, not safe execution or record authenticity.",
    "Reviewer names are labels, not authenticated identities; the local store is unsigned.",
    "Mutable action contents, referenced repository scripts and external dependencies are not resolved.",
    "Expressions are compared literally, never evaluated; runtime token and cloud access remain unknown.",
]
