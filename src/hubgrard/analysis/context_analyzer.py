"""Per-job static inference; ignored values never leave the syntax tree."""

from ruamel.yaml.nodes import MappingNode, SequenceNode

from ..models import InputError, JobContext
from ..parser import entries, is_string
from .confidence import classify
from .evidence_extractor import (
    ACTION,
    extract_step,
    has_expression,
    has_token_reference,
)
from .permission_mapper import load_catalog


def analyze_context(root: MappingNode, job_id: str) -> JobContext:
    workflow = entries(root)
    job = entries(workflow["jobs"][1])[job_id][1]
    fields = entries(job)
    unresolved = []
    if "uses" not in fields and (
        "runs-on" not in fields or not is_string(fields["runs-on"][1])
    ):
        unresolved.append("unresolved_runner")
    reusable = fields.get("uses", (None, None))[1]
    reference = (
        reusable.value
        if is_string(reusable)
        and len(reusable.value) <= 256
        and ACTION.fullmatch(reusable.value)
        else None
    )
    if set(workflow) - {"name", "run-name", "on", "permissions", "jobs"}:
        unresolved.append("unsupported_workflow_configuration")
    if set(fields) - {"name", "runs-on", "permissions", "steps", "if", "environment"}:
        unresolved.append("unsupported_job_configuration")
    if "uses" in fields:
        unresolved.append("reusable_workflow")
    if "if" in fields:
        unresolved.append("conditional_execution")
    if "environment" in fields:
        unresolved.append("deployment_environment")
    # Names are deliberately excluded: text in a display name cannot add authority.
    for key, (_, value) in fields.items():
        if key not in {"name", "steps"} and has_expression(value):
            unresolved.append("dynamic_configuration")
    steps = fields.get("steps", (None, None))[1]
    evidence = []
    if isinstance(steps, SequenceNode):
        if len(steps.value) > 100:
            raise InputError(
                "advice_limit",
                "Job exceeds the 100-step advice limit; remaining analysis is omitted.",
            )
        for step in steps.value:
            evidence.extend(extract_step(step, load_catalog()))
    elif "uses" not in fields:
        unresolved.append("missing_or_invalid_steps")
    for item in evidence:
        unresolved.extend(item.issues)
    if not evidence:
        unresolved.append("insufficient_evidence")
    unresolved = sorted(set(unresolved))
    operations = {item.operation for item in evidence}
    if "environment" in fields:
        operations.add("deployment")
    confidence = classify(evidence, unresolved)
    checkout_only = (
        confidence == "high"
        and len(evidence) == 1
        and evidence[0].action == "actions/checkout"
        and evidence[0].conditions_satisfied
    )
    return JobContext(
        evidence,
        sorted(operations or {"unknown_operations"}),
        confidence,
        unresolved,
        checkout_only,
        "if" in fields or "conditional_execution" in unresolved,
        "environment" in fields,
        "uses" in fields,
        has_token_reference(job)
        or ("env" in workflow and has_token_reference(workflow["env"][1])),
        any(e.kind == "shell" for e in evidence),
        reference,
    )
