"""Extract from already bounded syntax nodes; persist only classifications/digests."""

import re

from ruamel.yaml.nodes import MappingNode, ScalarNode, SequenceNode

from ..analysis.evidence_extractor import has_token_reference, scalars
from ..models import InputError
from ..parser import entries
from .canonicalizer import VERSION, canonical
from .context_models import COMPONENTS
from .fingerprint import combined, digest

WORKFLOW_KEYS = set(
    "name run-name on permissions env defaults concurrency jobs".split()
)
JOB_KEYS = set(
    "name permissions runs-on environment if needs container services strategy uses with secrets defaults env concurrency outputs steps timeout-minutes continue-on-error snapshot".split()
)
STEP_KEYS = set(
    "name id if uses run with env shell working-directory continue-on-error timeout-minutes".split()
)
ACTION = re.compile(
    r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)@([A-Za-z0-9_.+-]{1,64})\Z"
)


def node(mapping: dict, key: str):
    return mapping.get(key, (None, None))[1]


def select(mapping: dict, keys: tuple[str, ...]) -> dict:
    return {key: canonical(node(mapping, key)) for key in keys}


def action_metadata(step: dict, index: int) -> dict:
    value = node(step, "uses")
    ref = value.value if isinstance(value, ScalarNode) else ""
    match = ACTION.fullmatch(ref) if len(ref) <= 256 else None
    return {
        "index": index,
        "kind": "action" if value is not None else "script",
        "action": match[1] if match else None,
        "version": match[2] if match else None,
        "reference_digest": digest("reference", canonical(value)),
        "input_digest": digest("input", canonical(node(step, "with"))),
    }


def trigger_canonical(value):
    if isinstance(value, ScalarNode) and value.tag.endswith(":str"):
        return ["map", [[value.value, ["map", []]]]]
    if isinstance(value, SequenceNode):
        return ["map", sorted([[item.value, ["map", []]] for item in value.value])]
    if isinstance(value, MappingNode):
        return [
            "map",
            sorted(
                [
                    [
                        key.value,
                        ["map", []] if item.tag.endswith(":null") else canonical(item),
                    ]
                    for key, item in value.value
                ]
            ),
        ]
    return canonical(value)


def extract(
    root: dict, body: dict, *, repository_id: str, workflow: str, job: dict
) -> dict:
    result = {
        "schema_version": "1.0",
        "canonicalization_version": VERSION,
        "algorithm": "sha256",
        "repository_id": repository_id,
        "workflow": workflow,
        "job_id": job["job_id"],
        "authentication": {
            "token_reference": False,  # nosec B105: boolean presence metadata, not a credential
            "secret_reference": False,  # nosec B105: boolean presence metadata, not a credential
            "oidc_requested": job["permissions"].get("id-token") == "write",
            "token_input_declared": False,  # nosec B105: boolean presence metadata, not a credential
            "credential_persistence_configured": False,
        },
        "permissions": job["permissions"],
        "permission_source": job["permission_source"],
        "source_location": job["source_location"],
        "analysis_status": "complete",
        "components": {},
        "steps": [],
        "issues": [],
        "context_fingerprint": None,
    }
    try:
        if set(root) - WORKFLOW_KEYS or set(body) - JOB_KEYS:
            raise InputError("unsupported_context", "Unknown workflow or job fields.")
        raw_steps = node(body, "steps")
        if raw_steps is not None and not isinstance(raw_steps, SequenceNode):
            raise InputError("unsupported_context", "Steps must be a sequence.")
        if ("uses" in body) == ("steps" in body):
            raise InputError(
                "unsupported_context",
                "A job requires either steps or a reusable workflow reference.",
            )
        for mapping, keys in (
            (root, ("env", "defaults")),
            (body, ("env", "defaults", "strategy", "services", "outputs", "with")),
        ):
            for key in keys:
                if key in mapping and not isinstance(node(mapping, key), MappingNode):
                    raise InputError(
                        "unsupported_context", "Unsupported context field structure."
                    )
        steps = []
        for item in raw_steps.value if raw_steps else []:
            if not isinstance(item, MappingNode) or set(entries(item)) - STEP_KEYS:
                raise InputError("unsupported_context", "Unsupported step structure.")
            step = entries(item)
            if ("uses" in step) == ("run" in step):
                raise InputError(
                    "unsupported_context",
                    "A step requires exactly one action or script.",
                )
            for key in ("uses", "run", "shell", "working-directory"):
                if key in step and (
                    not isinstance(node(step, key), ScalarNode)
                    or not node(step, key).tag.endswith(":str")
                ):
                    raise InputError(
                        "unsupported_context",
                        "Execution fields require string scalars.",
                    )
            for key in ("with", "env"):
                if key in step and not isinstance(node(step, key), MappingNode):
                    raise InputError(
                        "unsupported_context",
                        "Step inputs and environment require mappings.",
                    )
            steps.append(step)
        if "unknown" in job["permissions"].values():
            raise InputError(
                "unknown_permissions", "Unknown declarations cannot be approved."
            )
        auth_nodes = [node(root, "env")] + [value for _, value in body.values()]
        result["authentication"].update(
            token_reference=any(
                has_token_reference(n) for n in auth_nodes if n is not None
            ),
            secret_reference=any(
                re.search(r"(?i)secrets\s*[.\[]", text)
                for n in auth_nodes
                if n is not None
                for text in scalars(n)
            )
            or ("secrets" in body),
            token_input_declared=any(
                any("token" in key.lower() for key in entries(node(step, "with")))
                for step in steps
                if "with" in step
            ),
            credential_persistence_configured=any(
                "persist-credentials" in entries(node(step, "with"))
                for step in steps
                if "with" in step
            ),
        )
        values = {
            "permissions": [
                select(root, ("permissions",)),
                select(body, ("permissions",)),
                job["permissions"],
                job["permission_source"],
            ],
            "triggers": trigger_canonical(node(root, "on")),
            "actions": [canonical(node(s, "uses")) for s in steps if "uses" in s],
            "scripts": [
                select(s, ("run", "shell", "working-directory"))
                for s in steps
                if "run" in s
            ],
            "inputs": [select(s, ("uses", "with")) for s in steps if "with" in s],
            "runner": canonical(node(body, "runs-on")),
            "environment": [
                select(root, ("env",)),
                select(body, ("env", "environment")),
                [select(s, ("env",)) for s in steps if "env" in s],
            ],
            "conditions": [
                select(body, ("if",)),
                [select(s, ("if",)) for s in steps if "if" in s],
            ],
            "defaults": [select(root, ("defaults",)), select(body, ("defaults",))],
            "authentication": [
                result["authentication"],
                select(body, ("secrets",)),
                select(root, ("env",)),
                select(body, ("env", "with")),
                [
                    select(s, ("env", "with", "run"))
                    for s in steps
                    if set(s) & {"env", "with", "run"}
                ],
            ],
            "reusable": select(body, ("uses", "with", "secrets")),
            # Hash the dependency graph conservatively when needs is present.
            "dependencies": [
                canonical(node(body, "needs")),
                canonical(node(root, "jobs")) if "needs" in body else ["missing"],
            ],
            "steps": canonical(raw_steps),
            "other": [
                select(root, ("concurrency", "run-name", "name")),
                select(
                    body,
                    tuple(
                        sorted(
                            JOB_KEYS
                            - {
                                "steps",
                                "permissions",
                                "runs-on",
                                "environment",
                                "if",
                                "needs",
                                "uses",
                                "with",
                                "secrets",
                                "defaults",
                                "env",
                            }
                        )
                    ),
                ),
            ],
        }
        result["components"] = {key: digest(key, values[key]) for key in COMPONENTS}
        result["steps"] = [action_metadata(step, i) for i, step in enumerate(steps)]
        result["context_fingerprint"] = combined(result)
    except InputError as exc:
        result.update(
            analysis_status="incomplete", components={}, steps=[], issues=[exc.code]
        )
    return result
