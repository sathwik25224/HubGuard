"""Load the packaged offline catalog and merge documented candidate permissions."""

import json
from functools import lru_cache
from importlib.resources import files

from ..models import Evidence

LEVEL_ORDER = {"none": 0, "read": 1, "write": 2}


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    data = json.loads(files("hubgrard.data").joinpath("action_rules.json").read_text())
    return {
        (rule["action"], version): rule
        for rule in data["rules"]
        for version in rule["supported_versions"]
    }


def map_permissions(evidence: list[Evidence]) -> dict[str, str]:
    result = {}
    for item in evidence:
        for scope, level in item.candidate_permissions.items():
            if LEVEL_ORDER[level] > LEVEL_ORDER.get(result.get(scope, "none"), 0):
                result[scope] = level
    return dict(sorted(result.items()))
