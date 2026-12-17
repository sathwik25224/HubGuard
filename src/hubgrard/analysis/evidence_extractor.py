"""Inspect syntax nodes without constructing or disclosing arbitrary input values."""

import re

from ruamel.yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from ..models import Evidence
from ..parser import entries, is_string, location

OPERATIONS = frozenset(
    (
        "repository_checkout",
        "testing",
        "building",
        "linting",
        "package_publishing",
        "release_management",
        "deployment",
        "issue_management",
        "pull_request_management",
        "unknown_operations",
    )
)
ACTION = re.compile(
    r"([A-Za-z0-9_-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)@([A-Za-z0-9_.-]{1,64})\Z"
)
# Hints only. A matching word never establishes a permission requirement.
HINTS = {
    "testing": r"\b(?:pytest|unittest|npm test|cargo test)\b",
    "building": r"\b(?:build|make|compile)\b",
    "linting": r"\b(?:ruff|flake8|eslint|pylint)\b",
    "package_publishing": r"\b(?:npm publish|twine upload|docker push)\b",
    "release_management": r"\bgh release\b",
    "deployment": r"\b(?:deploy|kubectl|terraform apply)\b",
    "issue_management": r"\bgh issue\b",
    "pull_request_management": r"\bgh pr\b",
}


def scalars(node: Node):
    if isinstance(node, ScalarNode):
        yield node.value
    elif isinstance(node, MappingNode):
        for key, value in node.value:
            yield key.value
            yield from scalars(value)
    elif isinstance(node, SequenceNode):
        for child in node.value:
            yield from scalars(child)


def has_expression(node: Node) -> bool:
    return any("${{" in value for value in scalars(node))


def has_token_reference(node: Node) -> bool:
    pattern = r"(?i)(github\s*(?:\.\s*token|\[\s*['\"]token['\"]\s*\])|github_token|secrets\s*[.\[])"
    return any(re.search(pattern, value) for value in scalars(node))


def extract_step(node: Node, catalog: dict) -> list[Evidence]:
    if not isinstance(node, MappingNode):
        return [
            Evidence(
                "unknown",
                "unknown_operations",
                location(node),
                issues=("invalid_step",),
            )
        ]
    fields = entries(node)
    token = has_token_reference(node)
    if "run" in fields:
        value = fields["run"][1]
        operations = [
            op
            for op, pattern in HINTS.items()
            if is_string(value) and re.search(pattern, value.value)
        ]
        return [
            Evidence(
                "shell",
                op,
                location(node),
                issues=("arbitrary_shell",),
                token_reference=token,
            )
            for op in operations or ["unknown_operations"]
        ]
    if "uses" not in fields or not is_string(fields["uses"][1]):
        return [
            Evidence(
                "unknown",
                "unknown_operations",
                location(node),
                issues=("invalid_step",),
            )
        ]
    uses = fields["uses"][1].value
    match = ACTION.fullmatch(uses) if len(uses) <= 256 else None
    action, version = match.groups() if match else (None, None)
    rule = catalog.get((action, version))
    issues = []
    if rule is None:
        issues.append("unsupported_action_or_version")
    if has_expression(node):
        issues.append("dynamic_configuration")
    if "if" in fields or "continue-on-error" in fields:
        issues.append("conditional_execution")
    if set(fields) - {"name", "id", "uses", "with", "if", "continue-on-error", "env"}:
        issues.append("unsupported_step_configuration")
    if "env" in fields:
        issues.append("environment_configuration")
    if "with" in fields:
        inputs = fields["with"][1]
        if not isinstance(inputs, MappingNode):
            issues.append("unsupported_inputs")
        else:
            values = entries(inputs)
            if any(k in values for k in ("token", "github-token", "ssh-key")):
                issues.append("custom_authentication")
            if rule and (
                set(values) - set(rule["relevant_inputs"])
                or any(not isinstance(v, ScalarNode) for _, v in values.values())
            ):
                issues.append("unresolved_inputs")
    if (
        rule
        and action in {"actions/setup-python", "actions/setup-node"}
        and "with" in fields
        and isinstance(fields["with"][1], MappingNode)
    ):
        for _, value in entries(fields["with"][1]).values():
            if not is_string(value) or not re.fullmatch(
                r"[0-9]+(?:\.(?:[0-9]+|x)){0,2}", value.value
            ):
                issues.append("unresolved_inputs")
    if rule and action == "actions/upload-artifact":
        inputs = (
            entries(fields["with"][1])
            if "with" in fields and isinstance(fields["with"][1], MappingNode)
            else {}
        )
        if (
            "path" not in inputs
            or not is_string(inputs["path"][1])
            or not inputs["path"][1].value
        ):
            issues.append("unresolved_inputs")
    return [
        Evidence(
            "action",
            rule["operation"] if rule else "unknown_operations",
            location(node),
            action,
            version,
            bool(rule),
            dict(rule["candidate_permissions"]) if rule and not issues else {},
            bool(rule) and not issues,
            tuple(sorted(set(issues))),
            token,
            list(rule["conditional_permissions"])
            if rule
            and set(issues).intersection({"custom_authentication", "unresolved_inputs"})
            else [],
        )
    ]
