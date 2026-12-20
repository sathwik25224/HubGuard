"""Versioned digest-only manifests and deterministic explanatory differences."""

import hashlib
import json
from collections import defaultdict, deque

from ..models import InputError
from ..policy.schema import validate_document
from .provider import safe_path


def fingerprint(manifest):
    payload = {k: v for k, v in manifest.items() if k != "digest"}
    payload["edges"] = [
        {k: v for k, v in edge.items() if k != "source_location"}
        for edge in manifest["edges"]
    ]
    payload["edges"].sort(key=lambda e: json.dumps(e, sort_keys=True))
    return hashlib.sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode()
    ).hexdigest()


def seal(manifest):
    return dict(manifest, digest=fingerprint(manifest))


def validate(manifest):
    validate_document(manifest, "dependency_manifest_schema.json")
    paths = [n["path"] for n in manifest["nodes"]]
    if (
        len(paths) != len(set(paths))
        or manifest["root"] != manifest["workflow"] + "#" + manifest["job_id"]
        or manifest["digest"] != fingerprint(manifest)
    ):
        raise InputError(
            "invalid_dependencies", "Dependency manifest bindings are inconsistent."
        )
    known_paths = set(paths)
    for path in paths:
        safe_path(path)
    unresolved = any(
        e["status"] not in {"resolved", "external"} for e in manifest["edges"]
    )
    if (manifest["analysis_status"] == "complete") != (
        not manifest["issues"] and not unresolved
    ):
        raise InputError(
            "invalid_dependencies", "Dependency completeness is inconsistent."
        )
    for edge in manifest["edges"]:
        if edge["source"] not in known_paths | {manifest["root"]}:
            raise InputError(
                "invalid_dependencies", "Dependency edge has an unknown source."
            )
        if edge["target"] is not None:
            safe_path(edge["target"])
        if edge["status"] == "resolved" and edge["target"] not in known_paths:
            raise InputError(
                "invalid_dependencies", "Resolved dependency is missing evidence."
            )


def shortest(manifest, target):
    adjacent = defaultdict(list)
    for edge in manifest["edges"]:
        if edge["target"]:
            adjacent[edge["source"]].append(edge["target"])
    root = manifest["root"]
    queue = deque([root])
    distance, count, chains = {root: 0}, {root: 1}, {root: [root]}
    while queue:
        source = queue.popleft()
        for child in sorted(adjacent[source]):
            candidate = distance[source] + 1
            if child not in distance:
                distance[child], count[child] = candidate, count[source]
                chains[child] = chains[source] + [child]
                queue.append(child)
            elif distance[child] == candidate:
                count[child] += count[source]
    return chains.get(target, []), max(0, count.get(target, 1) - 1)


def differences(before, after):
    result = []
    old = {n["path"]: n["digest"] for n in (before or {}).get("nodes", [])}
    new = {n["path"]: n["digest"] for n in (after or {}).get("nodes", [])}
    current = after or before
    for path in sorted(set(old) | set(new)):
        if old.get(path) == new.get(path):
            continue
        chain, others = shortest(after if path in new else before, path)
        result.append(
            {
                "workflow": current["workflow"],
                "job_id": current["job_id"],
                "path": path,
                "change_type": "added"
                if path not in old
                else "removed"
                if path not in new
                else "modified",
                "before_digest": old.get(path),
                "after_digest": new.get(path),
                "explanatory_path": chain,
                "other_shortest_paths": others,
                "affected_permissions": current["affected_permissions"],
            }
        )

    def states(m):
        return {
            (e["source"], e["target"], e["reference_type"]): (e["status"], e["reason"])
            for e in (m or {}).get("edges", [])
        }

    previous, following = states(before), states(after)
    for key in sorted(set(previous) | set(following), key=str):
        if previous.get(key) != following.get(key) and any(
            state and state[0] not in {"resolved", "external"}
            for state in (previous.get(key), following.get(key))
        ):
            result.append(
                {
                    "workflow": current["workflow"],
                    "job_id": current["job_id"],
                    "path": key[1],
                    "change_type": "unresolved_transition",
                    "before_digest": None,
                    "after_digest": None,
                    "explanatory_path": shortest(after or before, key[1])[0]
                    if key[1]
                    else [key[0]],
                    "other_shortest_paths": 0,
                    "affected_permissions": current["affected_permissions"],
                }
            )
    return result


def compare(before, after):
    old = {(m["workflow"], m["job_id"]): m for m in before}
    new = {(m["workflow"], m["job_id"]): m for m in after}
    return {
        "schema_version": "1.0",
        "base": before,
        "head": after,
        "changes": [
            c
            for key in sorted(set(old) | set(new))
            for c in differences(old.get(key), new.get(key))
        ],
        "limitations": [
            "Edges describe possible dependencies, not proof of execution.",
            "Dependency comments change byte digests and may require review.",
            "External packages/actions and runtime-generated content are not resolved.",
            "Other paths counts alternative shortest edge paths; longer paths and cyclic walks are not enumerated.",
        ],
    }
