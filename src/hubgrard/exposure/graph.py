"""Typed, job-scoped potential-exposure graphs. Never measured token use."""

from collections import Counter, deque
from dataclasses import asdict, dataclass
from typing import Literal

from ruamel.yaml.nodes import MappingNode, SequenceNode

from ..comparison.normalizer import canonical, stable_id
from ..comparison.snapshot import Snapshot, validate_snapshot
from ..context.extractor import ACTION
from ..models import InputError
from ..parser import entries, is_string, location
from .capabilities import catalog, describe

MAX_NODES = 50000
MAX_EDGES = 100000
MAX_STEPS = 5000
SHARED = (
    "Shared job declaration; this does not prove individual step use or runtime access."
)
NO_RUNTIME = "No runtime evidence"
LIMITATIONS = [
    "Potential access is derived from declarations, not observed activity.",
    "Co-location in a job never proves that an action used a permission.",
    "The capability catalog covers six scopes, not all GitHub resources or implicit access.",
    "An unobserved operation is not necessarily impossible.",
]


@dataclass(frozen=True)
class Node:
    id: str
    kind: Literal[
        "workflow", "job", "context", "step", "permission", "resource", "dependency"
    ]
    label: str
    workflow: str
    job_id: str | None
    source_location: dict | None
    evidence_type: str
    uncertainty: str


@dataclass(frozen=True)
class Edge:
    id: str
    source: str
    target: str
    relationship: str
    source_location: dict | None
    evidence_type: str
    uncertainty: str


def collect_steps(body):
    """Read only classifications/positions; never retain names, commands or inputs."""
    value = body.get("steps", (None, None))[1]
    if not isinstance(value, SequenceNode):
        return {"status": "unavailable", "steps": []}
    if len(value.value) > 100:
        raise InputError(
            "exposure_limit", "Exposure inventory exceeds the 100-step job limit."
        )
    result = []
    for index, item in enumerate(value.value):
        fields = entries(item) if isinstance(item, MappingNode) else {}
        ref = fields.get("uses", (None, None))[1]
        action = (
            ref.value
            if ref is not None
            and is_string(ref)
            and len(ref.value) <= 256
            and ACTION.fullmatch(ref.value)
            else None
        )
        kind = (
            "action" if "uses" in fields else "script" if "run" in fields else "unknown"
        )
        label = action or (
            "Local or unresolved action"
            if kind == "action"
            else "Run step"
            if kind == "script"
            else "Unsupported step"
        )
        result.append(
            {
                "position": index + 1,
                "label": label,
                "kind": kind,
                "source_location": asdict(location(item)),
                "signature": stable_id("step-signature", canonical(item)),
            }
        )
    return {"status": "complete", "steps": result}


def fallback_steps(job):
    # Older snapshots carry inference rows, not a complete ordered step inventory.
    grouped = {}
    for item in job["evidence"]:
        loc = item["source_location"]
        if loc is None:
            continue
        key = (loc["line"], loc["column"])
        label = item["action"] or "Static step evidence"
        if item.get("version") and item["action"]:
            label += "@" + item["version"]
        grouped.setdefault(
            key,
            {
                "position": None,
                "label": label,
                "kind": "evidence",
                "source_location": loc,
                "signature": stable_id("evidence-step", label, loc),
            },
        )
    return {"status": "partial", "steps": [grouped[k] for k in sorted(grouped)]}


class Graph:
    def __init__(self):
        self.nodes: dict[str, Node] = {}
        self.edges: dict[str, Edge] = {}

    def node(self, kind, identity, label, workflow, job_id, loc, evidence, uncertainty):
        identifier = stable_id("exposure-node", kind, *identity)
        if identifier not in self.nodes and len(self.nodes) >= MAX_NODES:
            raise InputError("exposure_limit", "Exposure graph exceeds its node limit.")
        self.nodes[identifier] = Node(
            identifier, kind, label, workflow, job_id, loc, evidence, uncertainty
        )
        return identifier

    def edge(self, source, target, relationship, loc, evidence, uncertainty):
        identifier = stable_id("exposure-edge", source, target, relationship, loc)
        if identifier not in self.edges and len(self.edges) >= MAX_EDGES:
            raise InputError("exposure_limit", "Exposure graph exceeds its edge limit.")
        self.edges[identifier] = Edge(
            identifier, source, target, relationship, loc, evidence, uncertainty
        )


def source(workflow, loc):
    return dict(file=workflow, **loc) if loc is not None else None


def build(snapshot: Snapshot | dict, *, workflow=None, job=None):
    if isinstance(snapshot, dict):
        snapshot = Snapshot(snapshot)
    validate_snapshot(snapshot.data)
    graph, jobs = Graph(), []
    manifests = {(m["workflow"], m["job_id"]): m for m in snapshot.dependency_manifests}
    step_count = 0
    for flow in snapshot.data["workflows"]:
        path = flow["path"]
        if workflow is not None and path != workflow:
            continue
        for body in flow["jobs"]:
            jid = body["job_id"]
            if job is not None and job != jid:
                continue
            key = (path, jid)
            loc = source(path, body["source_location"])
            wid = graph.node(
                "workflow",
                [path],
                path,
                path,
                None,
                None,
                "workflow_declaration",
                "Workflow source, not a run record.",
            )
            identifier = graph.node(
                "job",
                key,
                jid,
                path,
                jid,
                loc,
                "job_declaration",
                "Conditions and runtime settings may restrict execution.",
            )
            context = graph.node(
                "context",
                key,
                "Shared declared job context",
                path,
                jid,
                loc,
                "permission_resolution",
                SHARED,
            )
            graph.edge(
                wid, identifier, "contains_job", loc, "workflow_declaration", SHARED
            )
            graph.edge(
                identifier,
                context,
                "has_shared_context",
                loc,
                "permission_resolution",
                SHARED,
            )
            inventory = snapshot.exposure_steps.get(key) or fallback_steps(body)
            record = {
                "id": identifier,
                "workflow": path,
                "job_id": jid,
                "context_id": context,
                "declaration": body["declared_permissions"]["kind"],
                "permission_source": body["permission_source"],
                "inventory_status": inventory["status"],
                "steps": [],
                "grants": [],
                "dependencies": [],
                "known_restrictions": [],
                "unverified_restrictions": [
                    "Repository/organization token settings, fork restrictions, branch protection and external trust were not inspected."
                ],
                "observed": NO_RUNTIME,
            }
            for index, step in enumerate(inventory["steps"]):
                step_count += 1
                if step_count > MAX_STEPS:
                    raise InputError(
                        "exposure_limit",
                        "Exposure inventory exceeds the 5,000-step scan limit.",
                    )
                step_loc = source(path, step["source_location"])
                evidence = (
                    "step_declaration"
                    if inventory["status"] == "complete"
                    else "partial_static_evidence"
                )
                sid = graph.node(
                    "step",
                    [
                        *key,
                        step["position"]
                        if step["position"] is not None
                        else ["evidence", index],
                    ],
                    step["label"],
                    path,
                    jid,
                    step_loc,
                    evidence,
                    SHARED,
                )
                graph.edge(identifier, sid, "contains_step", step_loc, evidence, SHARED)
                graph.edge(
                    context, sid, "shares_declared_context", step_loc, evidence, SHARED
                )
                record["steps"].append(
                    dict(
                        step,
                        id=sid,
                        source_location=step_loc,
                        evidence_type=evidence,
                        uncertainty=SHARED,
                    )
                )
            declared = body["declared_permissions"]
            declarations = {d["scope"]: d for d in declared["declarations"]}
            for scope, level in sorted(body["permissions"].items()):
                permission_loc = source(
                    path, declarations.get(scope, declared).get("source_location")
                )
                resource, capability = describe(scope, level)
                uncertainty = (
                    "External trust is unknown; OIDC token requests do not establish cloud access."
                    if scope == "id-token"
                    else SHARED
                )
                pid = graph.node(
                    "permission",
                    [*key, scope],
                    scope + ": " + level,
                    path,
                    jid,
                    permission_loc,
                    "permission_resolution",
                    uncertainty,
                )
                graph.edge(
                    identifier,
                    pid,
                    "declares_permission",
                    permission_loc,
                    "permission_resolution",
                    uncertainty,
                )
                graph.edge(
                    context,
                    pid,
                    "shared_declaration",
                    permission_loc,
                    "permission_resolution",
                    uncertainty,
                )
                rid = None
                if resource is not None:
                    rid = graph.node(
                        "resource",
                        [*key, scope],
                        resource,
                        path,
                        jid,
                        permission_loc,
                        "capability_catalog",
                        uncertainty,
                    )
                    graph.edge(
                        pid,
                        rid,
                        "potential_resource",
                        permission_loc,
                        "capability_catalog",
                        uncertainty,
                    )
                record["grants"].append(
                    {
                        "id": pid,
                        "scope": scope,
                        "level": level,
                        "resource": resource,
                        "resource_id": rid,
                        "capability": capability,
                        "source_location": permission_loc,
                        "evidence_type": "permission_resolution",
                        "uncertainty": uncertainty,
                    }
                )
                if level == "none":
                    record["known_restrictions"].append(
                        scope + ": none (declared configurable access absent)"
                    )
            if declared["kind"] == "write-all":
                record["unverified_restrictions"].append(
                    "Broad write-all declaration; the six-scope view is not exhaustive coverage of GitHub resources."
                )
            manifest = manifests.get(key)
            if manifest is not None:
                from ..dependencies.manifest import validate as validate_manifest

                validate_manifest(manifest)
                dep_ids = {manifest["root"]: identifier}
                for item in manifest["nodes"]:
                    did = graph.node(
                        "dependency",
                        [*key, item["path"]],
                        item["path"],
                        path,
                        jid,
                        None,
                        "dependency_manifest",
                        "Possible dependency, not proof of execution or token use.",
                    )
                    dep_ids[item["path"]] = did
                    record["dependencies"].append(
                        {"id": did, "path": item["path"], "digest": item["digest"]}
                    )
                for edge in manifest["edges"]:
                    if edge["source"] in dep_ids and edge["target"] in dep_ids:
                        edge_loc = source(
                            path
                            if edge["source"] == manifest["root"]
                            else edge["source"],
                            edge["source_location"],
                        )
                        graph.edge(
                            dep_ids[edge["source"]],
                            dep_ids[edge["target"]],
                            "possible_dependency",
                            edge_loc,
                            "dependency_manifest",
                            "Possible dependency; individual step use is not established.",
                        )
            jobs.append(record)
    if (workflow is not None or job is not None) and not jobs:
        raise InputError(
            "exposure_filter", "No analyzed job matches the requested exposure filter."
        )
    jobs.sort(key=lambda j: (j["workflow"], j["job_id"]))
    result = {
        "schema_version": "1.0",
        "report_type": "exposure",
        "catalog_version": catalog()["schema_version"],
        "analysis_status": snapshot.data["analysis_status"],
        "source_status": snapshot.data["source_status"],
        "runtime_evidence": NO_RUNTIME,
        "nodes": [asdict(graph.nodes[k]) for k in sorted(graph.nodes)],
        "edges": [asdict(graph.edges[k]) for k in sorted(graph.edges)],
        "jobs": jobs,
        "summary": totals(jobs, len(graph.nodes), len(graph.edges)),
        "limitations": LIMITATIONS,
        "changes": [],
        "comparison_status": "not_requested",
    }
    validate(result)
    return result


def totals(jobs, nodes, edges):
    grants = [p for j in jobs for p in j["grants"]]
    return {
        "jobs": len(jobs),
        "steps": sum(len(j["steps"]) for j in jobs),
        "nodes": nodes,
        "edges": edges,
        "declared_grants": sum(p["level"] in ("read", "write") for p in grants),
        "potential_resources": sum(p["resource"] is not None for p in grants),
        "unknown_permissions": sum(p["level"] == "unknown" for p in grants),
        "absent_permissions": sum(p["level"] == "none" for p in grants),
        "shared_step_grants": sum(
            len(j["steps"]) * sum(p["level"] in ("read", "write") for p in j["grants"])
            for j in jobs
        ),
        "partial_inventories": sum(j["inventory_status"] != "complete" for j in jobs),
        "observed_records": 0,
    }


def validate(data):
    from ..policy.schema import validate_document

    validate_document(data, "exposure_schema.json")
    nodes = {n["id"]: n for n in data["nodes"]}
    if len(nodes) != len(data["nodes"]) or len({e["id"] for e in data["edges"]}) != len(
        data["edges"]
    ):
        raise InputError("invalid_exposure", "Duplicate exposure identity.")
    reachable = {k for k, n in nodes.items() if n["kind"] == "workflow"}
    adjacency = {}
    for edge in data["edges"]:
        if edge["source"] not in nodes or edge["target"] not in nodes:
            raise InputError(
                "invalid_exposure", "Exposure edge references missing evidence."
            )
        a, b = nodes[edge["source"]], nodes[edge["target"]]
        if (
            a["workflow"] != b["workflow"]
            or a["job_id"] is not None
            and a["job_id"] != b["job_id"]
        ):
            raise InputError(
                "invalid_exposure", "Exposure edge crosses job boundaries."
            )
        adjacency.setdefault(edge["source"], []).append(edge["target"])
    queue = deque(reachable)
    while queue:
        for child in adjacency.get(queue.popleft(), []):
            if child not in reachable:
                reachable.add(child)
                queue.append(child)
    if reachable != set(nodes) or data["summary"] != totals(
        data["jobs"], len(nodes), len(data["edges"])
    ):
        raise InputError(
            "invalid_exposure",
            "Exposure evidence is disconnected or totals are inconsistent.",
        )
    for job in data["jobs"]:
        for item in [job, *job["steps"], *job["grants"], *job["dependencies"]]:
            if item["id"] not in nodes or (
                nodes[item["id"]]["workflow"],
                nodes[item["id"]]["job_id"],
            ) != (job["workflow"], job["job_id"]):
                raise InputError(
                    "invalid_exposure", "Exposure job bindings are inconsistent."
                )


def compare(before, after):
    if (
        before["analysis_status"] != "complete"
        or after["analysis_status"] != "complete"
    ):
        after["comparison_status"] = "incomplete"
        return
    old, new = (
        {(j["workflow"], j["job_id"]): j for j in data["jobs"]}
        for data in (before, after)
    )
    changes = []
    for key in sorted(set(old) | set(new)):
        previous, current = old.get(key), new.get(key)
        prior = {g["scope"]: g for g in (previous or {}).get("grants", [])}
        following = {g["scope"]: g for g in (current or {}).get("grants", [])}
        old_steps = Counter(s["signature"] for s in (previous or {}).get("steps", []))
        new_steps = Counter(s["signature"] for s in (current or {}).get("steps", []))
        added = (
            sum((new_steps - old_steps).values())
            if previous
            and current
            and previous["inventory_status"]
            == current["inventory_status"]
            == "complete"
            else 0
        )
        for scope in sorted(set(prior) | set(following)):
            a, b = prior.get(scope), following.get(scope)
            left = (a or prior.get("*") or {}).get("level")
            right = (b or following.get("*") or {}).get("level")

            def active(level):
                return level in ("read", "write")

            kind = None
            if left == "unknown" or right == "unknown":
                if left != right:
                    kind = "UNKNOWN_TRANSITION"
            elif active(right) and (
                not active(left) or left == "read" and right == "write"
            ):
                kind = "NEW_POTENTIAL_ACCESS"
            elif active(left) and (
                not active(right) or left == "write" and right == "read"
            ):
                kind = "REMOVED_OR_REDUCED_GRANT"
            elif active(right) and left == right and added:
                kind = "UNCHANGED_GRANT_NEW_STEPS"
            if kind:
                changes.append(
                    {
                        "workflow": key[0],
                        "job_id": key[1],
                        "job_anchor": current["id"] if current else None,
                        "scope": scope,
                        "before_level": left,
                        "after_level": right,
                        "resource": (b or a)["resource"],
                        "change_type": kind,
                        "new_steps": added,
                        "evidence_type": "snapshot_comparison",
                        "uncertainty": SHARED,
                    }
                )
    after["changes"] = changes
    after["comparison_status"] = "complete"
