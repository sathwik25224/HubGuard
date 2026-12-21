"""Small packaged catalog, verified offline at load time against scope syntax."""

import json
from functools import lru_cache
from importlib.resources import files

from ..models import InputError
from ..permissions import SCOPE_LEVELS


@lru_cache(maxsize=1)
def catalog():
    result = json.loads(
        files("hubgrard.data").joinpath("capabilities.json").read_text()
    )
    for scope, entry in result["scopes"].items():
        if set(entry) - {"resource"} != SCOPE_LEVELS[scope] - {"none"}:
            raise InputError(
                "invalid_capability_catalog",
                "Capability catalog levels disagree with the permission model.",
            )
    return result


def describe(scope, level):
    item = catalog()["scopes"].get(scope)
    if level == "none":
        return None, "No declared access for this configurable scope."
    if level == "unknown":
        return (
            None,
            "Default or unsupported declaration is unresolved; no resource access is inferred.",
        )
    if item is None or level not in item:
        return (
            None,
            "Scope is outside the six-scope capability catalog; no resource mapping is asserted.",
        )
    return item["resource"], item[level]
