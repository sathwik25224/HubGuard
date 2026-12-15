"""Declared permission precedence and a versioned snapshot of configurable scopes."""

import re

from ruamel.yaml.nodes import MappingNode, Node, ScalarNode

from .models import Diagnostic, Permission, PermissionBlock, ScopeDeclaration
from .parser import is_string, location

# GitHub workflow syntax, checked 2026-12-15. Runtime policy is deliberately absent.
SCOPE_LEVELS = {
    scope: frozenset(("read", "write", "none"))
    for scope in (
        "actions", "artifact-metadata", "attestations", "checks", "code-quality",
        "contents", "deployments", "discussions", "issues", "packages",
        "pages", "pull-requests", "security-events", "statuses",
    )
}
SCOPE_LEVELS["id-token"] = frozenset(("write", "none"))
SCOPE_LEVELS["copilot-requests"] = frozenset(("write", "none"))
SCOPE_LEVELS["models"] = frozenset(("read", "none"))
SCOPE_LEVELS["vulnerability-alerts"] = frozenset(("read", "none"))
SCOPE_NAME = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
LEVELS = frozenset(("read", "write", "none"))


def parse_permissions(
    pair: tuple[ScalarNode, Node] | None, file: str, job_id: str | None = None
) -> tuple[PermissionBlock, list[Diagnostic]]:
    if pair is None:
        return PermissionBlock("absent"), []
    key, node = pair
    source = location(key)
    if is_string(node) and node.value in ("read-all", "write-all"):
        return PermissionBlock(node.value, source), []
    if not isinstance(node, MappingNode):
        return PermissionBlock("invalid", source, valid=False), [Diagnostic(
            "invalid_permissions", "Permissions must be {}, read-all, write-all or a scope mapping.",
            file, job_id, source_location=source,
        )]
    declarations = []
    diagnostics = []
    for scope_node, value in node.value:
        scope = scope_node.value
        valid_name = bool(SCOPE_NAME.fullmatch(scope))
        visible_scope = scope if valid_name else "[invalid-scope]"
        known = scope in SCOPE_LEVELS
        level = value.value if is_string(value) and value.value in LEVELS else None
        valid_level = level in SCOPE_LEVELS.get(scope, LEVELS)
        supported = known and valid_level
        declarations.append(ScopeDeclaration(visible_scope, level, supported, location(scope_node)))
        if not known:
            diagnostics.append(Diagnostic(
                "unsupported_scope", "Permission scope is unsupported by this catalog; no access is inferred for it.",
                file, job_id, visible_scope, location(scope_node),
            ))
        if not valid_level:
            diagnostics.append(Diagnostic(
                "invalid_scope_level", "Permission level is invalid for this scope; arbitrary values are not echoed.",
                file, job_id, visible_scope, location(scope_node),
            ))
    block = PermissionBlock("mapping" if node.value else "empty", source,
                            sorted(declarations, key=lambda item: item.scope), not diagnostics)
    return block, diagnostics


def resolve_permissions(
    workflow: PermissionBlock, job: PermissionBlock
) -> tuple[str, PermissionBlock, list[Permission]]:
    if job.kind != "absent":
        source, selected = "job", job
    elif workflow.kind != "absent":
        source, selected = "workflow", workflow
    else:
        source, selected = "default", workflow
    if selected.kind in ("absent", "invalid"):
        return source, selected, [Permission("*", "unknown", False, "unknown_default" if selected.kind == "absent" else "invalid", selected.source_location)]
    explicit = {item.scope: item for item in selected.declarations}
    permissions = []
    for scope, allowed in sorted(SCOPE_LEVELS.items()):
        if scope in explicit:
            item = explicit[scope]
            permissions.append(Permission(scope, item.declared_level, item.supported, "explicit", item.source_location))
        else:
            level = "none"
            if selected.kind == "write-all":
                level = "write" if "write" in allowed else "read"
            elif selected.kind == "read-all":
                level = "read" if "read" in allowed else "none"
            derivation = "shorthand" if selected.kind in ("read-all", "write-all") else "omitted"
            permissions.append(Permission(scope, level, True, derivation, selected.source_location))
    for item in selected.declarations:
        if item.scope not in SCOPE_LEVELS:
            permissions.append(Permission(item.scope, item.declared_level, False, "explicit", item.source_location))
    return source, selected, sorted(permissions, key=lambda item: item.scope)
