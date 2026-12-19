"""Typed YAML syntax normalization; never reconstruct arbitrary YAML objects."""

import json
from decimal import Decimal, InvalidOperation

from ruamel.yaml.nodes import MappingNode, ScalarNode, SequenceNode

from ..models import InputError

VERSION = "1.0"


def serialize(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")


def canonical(node) -> list:
    if node is None:
        return ["missing"]
    if isinstance(node, MappingNode):
        return [
            "map",
            sorted([[key.value, canonical(value)] for key, value in node.value]),
        ]
    if isinstance(node, SequenceNode):
        return ["sequence", [canonical(value) for value in node.value]]
    if not isinstance(node, ScalarNode):
        raise InputError("unsupported_context", "Unsupported context structure.")
    kind = node.tag.removeprefix("tag:yaml.org,2002:")
    value = node.value
    try:
        if kind == "null":
            return ["null"]
        if kind == "bool":
            return ["bool", value.lower() == "true"]
        if kind == "int":
            raw = value.replace("_", "")
            signless = raw.lstrip("+-")
            base = 0 if signless.startswith(("0x", "0o", "0b")) else 10
            return ["int", str(int(raw, base))]
        if kind == "float":
            number = Decimal(value.replace("_", ""))
            if not number.is_finite():
                raise ValueError
            # Work on the coefficient tuple: no rounding or exponent expansion.
            sign, digits, exponent = number.as_tuple()
            digits = list(digits)
            while len(digits) > 1 and digits[-1] == 0:
                digits.pop()
                exponent += 1
            if not any(digits):
                return ["float", 0, [0], 0]
            return ["float", sign, digits, exponent]
        if kind == "str":
            return ["str", value]
    except (ValueError, InvalidOperation, OverflowError):
        pass
    raise InputError(
        "unsupported_context", "Unsupported or ambiguous scalar in context."
    )
