"""Review signals about declarations, never claims of exploitable runtime access."""

from .models import Finding, PermissionBlock

SENSITIVE_WRITES = frozenset(("contents", "packages", "id-token"))
OIDC_REASON = (
    "id-token: write allows requesting an OIDC token. This may be a legitimate capability; "
    "review its necessity and trust policy. It does not establish cloud access."
)


def evaluate(file: str, job_id: str, triggers: list[str], source: str, block: PermissionBlock) -> list[Finding]:
    def finding(scope, level, loc, rule_id, severity, category, reason):
        return Finding(file, job_id, triggers, scope, level, loc, source, rule_id, severity, category, reason)

    if block.kind == "write-all":
        return [finding("*", "write-all", block.source_location, "PG001", "warning", "broad_access",
                        "Job declares broad write-all permissions; review whether narrower scopes suffice. Runtime grants are unknown.")]
    if block.kind == "absent":
        return [finding("*", "unknown", None, "PG003", "notice", "unknown_default",
                        "No job or workflow permission block is declared; the configured default and runtime access are unknown.")]
    return [
        finding(item.scope, "write", item.source_location, "PG002", "notice", "capability_review",
                OIDC_REASON if item.scope == "id-token" else
                "Explicit sensitive write capability may be legitimate; review whether this job requires it. Runtime grants are unknown.")
        for item in block.declarations
        if item.scope in SENSITIVE_WRITES and item.declared_level == "write" and item.supported
    ]
