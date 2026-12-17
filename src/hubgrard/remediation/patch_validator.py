"""Reparse both byte snapshots and allow only one monotonic permission replacement."""

from ruamel.yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from ..analysis.context_analyzer import analyze_context
from ..analysis.permission_mapper import LEVEL_ORDER
from ..models import InputError
from ..parser import entries, parse_workflow, parse_yaml
from ..permissions import parse_permissions, resolve_permissions


def semantic(node: Node):
    if isinstance(node, ScalarNode):
        return node.tag, node.value
    if isinstance(node, SequenceNode):
        return node.tag, tuple(semantic(child) for child in node.value)
    return node.tag, tuple(sorted((semantic(k), semantic(v)) for k, v in node.value))


def without_permissions(root: MappingNode, job_id: str):
    # Only the newly parsed in-memory tree is changed; no YAML construction or I/O.
    job = entries(entries(root)["jobs"][1])[job_id][1]
    job.value = [(k, v) for k, v in job.value if k.value != "permissions"]
    return semantic(root)


def validate_patch(original: bytes, proposed: bytes, job_id: str) -> bool:
    try:
        before, after = parse_workflow(original), parse_workflow(proposed)
        a, b = parse_yaml(original), parse_yaml(proposed)
        if (
            not analyze_context(a, job_id).checkout_only
            or not analyze_context(b, job_id).checkout_only
        ):
            return False
        old_workflow, old_errors = parse_permissions(before.permissions, "")
        new_workflow, new_errors = parse_permissions(after.permissions, "")
        if old_errors or new_errors or len(before.jobs) != len(after.jobs):
            return False
        reduced = False
        for old, new in zip(before.jobs, after.jobs, strict=True):
            if old.job_id != new.job_id:
                return False
            old_block, old_errors = parse_permissions(old.permissions, "")
            new_block, new_errors = parse_permissions(new.permissions, "")
            if old_errors or new_errors:
                return False
            _, _, old_rows = resolve_permissions(old_workflow, old_block)
            _, _, new_rows = resolve_permissions(new_workflow, new_block)
            old_levels = {p.scope: p.declared_level for p in old_rows}
            new_levels = {p.scope: p.declared_level for p in new_rows}
            if old.job_id != job_id:
                if old_levels != new_levels:
                    return False
                continue
            if new_block.kind != "mapping" or {
                d.scope: d.declared_level for d in new_block.declarations
            } != {"contents": "read"}:
                return False
            if old_levels.keys() != new_levels.keys():
                return False
            for scope, level in new_levels.items():
                if level not in LEVEL_ORDER or old_levels[scope] not in LEVEL_ORDER:
                    return False
                if LEVEL_ORDER[level] > LEVEL_ORDER[old_levels[scope]]:
                    return False
                reduced |= LEVEL_ORDER[level] < LEVEL_ORDER[old_levels[scope]]
        return reduced and without_permissions(a, job_id) == without_permissions(
            b, job_id
        )
    except (InputError, KeyError, TypeError, ValueError):
        return False
