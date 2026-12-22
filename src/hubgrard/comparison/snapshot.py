"""Snapshots reuse the scanner and offline Day 2 analysis over one byte snapshot."""

import json
from dataclasses import dataclass, field
from typing import Any

from ruamel.yaml.nodes import MappingNode, SequenceNode

from ..discovery import discover
from ..models import InputError
from ..parser import entries, parse_yaml
from ..permissions import SCOPE_LEVELS
from ..policy.schema import decode_bounded, validate_document
from ..reporting.advice_report import advise
from .normalizer import canonical, finding_id, stable_id


@dataclass
class Snapshot:
    data: dict
    contexts: dict[tuple[str, str], dict[str, Any]] = field(
        default_factory=dict, repr=False
    )

    security_contexts: list[dict] = field(default_factory=list, repr=False)
    dependency_manifests: list[dict] = field(default_factory=list, repr=False)
    exposure_steps: dict[tuple[str, str], dict] = field(
        default_factory=dict, repr=False
    )

    def to_dict(self) -> dict:
        validate_snapshot(self.data)
        return self.data


def validate_snapshot(data: dict) -> None:
    validate_document(data, "snapshot_schema.json")
    seen = set()
    for workflow in data["workflows"]:
        if workflow["path"] in seen:
            raise InputError("invalid_snapshot", "Duplicate workflow identity.")
        seen.add(workflow["path"])
        if workflow["workflow_id"] != workflow["path"]:
            raise InputError(
                "invalid_snapshot", "Workflow identifier must equal its relative path."
            )
        jobs = set()
        for job in workflow["jobs"]:
            if job["job_id"] in jobs:
                raise InputError("invalid_snapshot", "Duplicate job identity.")
            jobs.add(job["job_id"])
            for scope, level in job["permissions"].items():
                if level != "unknown" and (
                    scope not in SCOPE_LEVELS or level not in SCOPE_LEVELS[scope]
                ):
                    raise InputError(
                        "invalid_snapshot", "Invalid scope-specific permission level."
                    )
            for finding in job["findings"]:
                if (
                    finding["file"] != workflow["path"]
                    or finding["job_id"] != job["job_id"]
                    or finding["id"] != finding_id(finding)
                ):
                    raise InputError("invalid_snapshot", "Invalid finding identity.")


def decode_snapshot(raw: bytes) -> dict:
    data = decode_bounded(raw, 16 * 1024 * 1024, 32)
    validate_snapshot(data)
    return data


def build_snapshot(
    path: str, *, repository_id: str | None = None, track_dependencies: bool = False
) -> Snapshot:
    if track_dependencies:
        from ..dependencies.graph import Tracker
        from ..dependencies.provider import DiskProvider

        provider = DiskProvider(path)
        try:
            return _build_snapshot(
                path, repository_id=repository_id, tracker=Tracker(provider)
            )
        finally:
            provider.close()
    return _build_snapshot(path, repository_id=repository_id)


def _build_snapshot(
    path: str, *, repository_id=None, tracker=None, discovery=None
) -> Snapshot:
    discovery = discover(path) if discovery is None else discovery
    advice = advise(path, no_ai=True, discovery=discovery)
    result = Snapshot(
        {
            "schema_version": "1.0",
            "report_type": "snapshot",
            "scanner_version": advice["scanner_version"],
            "catalog_version": advice["catalog_version"],
            "analysis_status": "incomplete"
            if advice["analysis_status"] == "incomplete"
            else "complete",
            "source_status": advice["analysis_status"],
            "runtime_access": "unknown",
            "workflows": [],
            "diagnostics": advice["diagnostics"],
            "limitations": advice["limitations"],
        }
    )
    by_file = {w["file"]: w for w in advice["workflows"]}
    job_map = {}
    for job in advice["jobs"]:
        job_map.setdefault(job["workflow"], []).append(job)
    for file in discovery.files:
        if file.file not in by_file:
            continue
        root = entries(parse_yaml(file.content))
        workflow = by_file[file.file]
        normalized = {
            "path": file.file,
            "workflow_id": file.file,
            "triggers": workflow["triggers"],
            "declared_permissions": workflow["workflow_permissions"],
            "jobs": [],
        }
        for job in job_map.get(file.file, []):
            body = entries(entries(root["jobs"][1])[job["job_id"]][1])
            from ..exposure.graph import collect_steps

            result.exposure_steps[(file.file, job["job_id"])] = collect_steps(body)
            actions = []
            step_nodes = body.get("steps", (None, None))[1]
            if isinstance(step_nodes, SequenceNode):
                actions = [
                    canonical(entries(n).get("uses", (None, None))[1])
                    for n in step_nodes.value
                    if isinstance(n, MappingNode) and "uses" in entries(n)
                ]
            context = {
                "triggers": tuple(job["triggers"]),
                "trigger_configuration": canonical(root["on"][1]),
                "runner": canonical(body.get("runs-on", (None, None))[1]),
                "environment": canonical(body.get("environment", (None, None))[1]),
                "actions": actions + [canonical(body.get("uses", (None, None))[1])],
            }
            result.contexts[(file.file, job["job_id"])] = context
            evidence = []
            for index, item in enumerate(job["evidence"]):
                evidence.append(
                    {
                        "id": stable_id(
                            "evidence",
                            file.file,
                            job["job_id"],
                            index,
                            item["kind"],
                            item["action"],
                            item["version"],
                            item["operation"],
                        ),
                        "kind": item["kind"],
                        "action": item["action"],
                        "version": item["version"],
                        "operation": item["operation"],
                        "source_location": item["source_location"],
                    }
                )
            findings = [
                dict(finding, id=finding_id(finding)) for finding in job["findings"]
            ]
            selected = (
                job["declared_permissions"]["job_block"]
                if job["declared_permissions"]["source"] == "job"
                else workflow["workflow_permissions"]
            )
            normalized["jobs"].append(
                {
                    "job_id": job["job_id"],
                    "source_location": job["source_location"],
                    "triggers": job["triggers"],
                    "permission_source": job["declared_permissions"]["source"],
                    "declared_permissions": selected,
                    "permissions": {
                        p["scope"]: p["declared_level"]
                        if p["supported"] and p["declared_level"]
                        else "unknown"
                        for p in job["declared_permissions"]["resolved"]
                    },
                    "findings": findings,
                    "evidence": evidence,
                    "recommendation_confidence": job["recommendation_confidence"],
                    "unresolved": job["context"]["unresolved"],
                    "recommendation": job["recommendation"],
                    "impact_analysis": job["impact_analysis"],
                    "limitations": job["limitations"],
                }
            )
            manifest = None
            if tracker is not None:
                from ..dependencies.manifest import validate

                manifest = tracker.build(
                    file.file,
                    job["job_id"],
                    root,
                    body,
                    normalized["jobs"][-1]["permissions"],
                )
                validate(manifest)
                result.dependency_manifests.append(manifest)
                if manifest["analysis_status"] != "complete":
                    result.data["analysis_status"] = "incomplete"
            if repository_id is not None:
                from ..context.extractor import extract

                result.security_contexts.append(
                    extract(
                        root,
                        body,
                        repository_id=repository_id,
                        workflow=file.file,
                        job=normalized["jobs"][-1],
                    )
                )
                if manifest is not None:
                    from ..context.fingerprint import combined

                    secured = result.security_contexts[-1]
                    secured.update(schema_version="1.1", dependency_manifest=manifest)
                    if manifest["analysis_status"] != "complete":
                        secured.update(
                            analysis_status="incomplete",
                            components={},
                            steps=[],
                            context_fingerprint=None,
                        )
                        secured["issues"] = sorted(
                            set(secured["issues"] + ["incomplete_dependencies"])
                        )
                    elif secured["analysis_status"] == "complete":
                        secured["components"]["file_dependencies"] = manifest["digest"]
                        secured["context_fingerprint"] = combined(secured)
        result.data["workflows"].append(normalized)
    result.data = json.loads(json.dumps(result.data))
    validate_snapshot(result.data)
    return result
