"""Canonical configuration comparisons; private context values are never reported."""

import hashlib
import json
from typing import Any

from ruamel.yaml.nodes import Node, ScalarNode, SequenceNode


def canonical(node: Node | None) -> Any:
    if node is None:
        return None
    if isinstance(node, ScalarNode):
        return node.tag, node.value
    if isinstance(node, SequenceNode):
        return node.tag, tuple(canonical(child) for child in node.value)
    return node.tag, tuple(
        sorted((key.value, canonical(value)) for key, value in node.value)
    )


def stable_id(kind: str, *fields: Any) -> str:
    # Finding/evidence identifiers only; not approval or context fingerprints.
    content = json.dumps(
        [kind, *fields], sort_keys=True, ensure_ascii=True, separators=(",", ":")
    )
    return kind + "-" + hashlib.sha256(content.encode()).hexdigest()


def finding_id(finding: dict) -> str:
    return stable_id(
        "finding",
        finding["rule_id"],
        finding["file"],
        finding["job_id"],
        finding["scope"],
        finding["category"],
    )
