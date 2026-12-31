"""Match bounded static matrix identities; never evaluate workflow expressions."""

import hashlib
import itertools
import json

from ruamel.yaml.nodes import MappingNode, ScalarNode, SequenceNode

from ..models import InputError
from ..parser import entries
from .schema import LABEL, timestamp

MAX_VARIANTS = 256


def matrix_key(matrix: dict) -> str:
    return json.dumps(matrix, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def matrix_id(matrix: dict) -> str:
    return hashlib.sha256(matrix_key(matrix).encode()).hexdigest()


def scalar(node):
    if not isinstance(node, ScalarNode):
        raise ValueError
    kind = node.tag.rsplit(":", 1)[-1]
    if kind == "str" and LABEL.fullmatch(node.value):
        return node.value
    if kind == "bool" and node.value.lower() in {"true", "false"}:
        return node.value.lower() == "true"
    if kind == "int" and node.value.isascii() and node.value.lstrip("-").isdigit():
        number = int(node.value)
        if -(2**31) <= number < 2**31:
            return number
    raise ValueError


def variants(body: dict) -> list[dict] | None:
    """None means unresolved, never a fabricated non-matrix identity."""
    if "strategy" not in body:
        return [{}]
    try:
        if not isinstance(body["strategy"][1], MappingNode):
            raise ValueError
        strategy = entries(body["strategy"][1])
        if "matrix" not in strategy:
            return [{}]
        if not isinstance(strategy["matrix"][1], MappingNode):
            raise ValueError
        mapping = entries(strategy["matrix"][1])
        axes, extra = {}, {}
        for key, (_, value) in mapping.items():
            if (
                not LABEL.fullmatch(key)
                or not isinstance(value, SequenceNode)
                or len(value.value) > MAX_VARIANTS
            ):
                raise ValueError
            if key in {"include", "exclude"}:
                extra[key] = []
                for item in value.value:
                    if not isinstance(item, MappingNode):
                        raise ValueError
                    row = {k: scalar(v) for k, (_, v) in entries(item).items()}
                    if (
                        not row
                        or len(row) > 16
                        or any(not LABEL.fullmatch(k) for k in row)
                    ):
                        raise ValueError
                    extra[key].append(row)
            else:
                axes[key] = [scalar(item) for item in value.value]
                if not axes[key]:
                    raise ValueError
        if len(axes) > 16:
            raise ValueError
        count = 1
        for values in axes.values():
            count *= len(values)
        if count > MAX_VARIANTS:
            raise ValueError
        base = (
            [
                dict(zip(axes, product, strict=True))
                for product in itertools.product(*axes.values())
            ]
            if axes
            else []
        )

        # Type-sensitive equality prevents YAML booleans from matching integer identities.
        def agrees(row, part):
            return all(
                k in row and matrix_key({k: row[k]}) == matrix_key({k: v})
                for k, v in part.items()
            )

        base = [
            row
            for row in base
            if not any(agrees(row, excluded) for excluded in extra.get("exclude", []))
        ]
        expanded = [dict(row) for row in base]
        additions = []
        for included in extra.get("include", []):
            matched = False
            for original, row in zip(base, expanded, strict=True):
                if agrees(original, {k: v for k, v in included.items() if k in axes}):
                    row.update(included)
                    matched = True
            if not matched:
                additions.append(included)
        result = expanded + additions
        if (
            not result
            or len(result) > MAX_VARIANTS
            or any(len(row) > 16 for row in result)
        ):
            raise ValueError
        return [
            dict(json.loads(key)) for key in sorted({matrix_key(row) for row in result})
        ]
    except (ValueError, InputError, AttributeError):
        return None


def mismatch(record, *, repository_id, commit, jobs, now, max_age_days):
    if record["repository_id"] != repository_id:
        return "wrong_repository"
    if record["commit_id"] != commit:
        return "stale_commit"
    job = jobs.get((record["workflow"], record["job_id"]))
    if job is None:
        return "unknown_job"
    fingerprint = record["context_fingerprint"]
    if fingerprint is not None and fingerprint != job["context_fingerprint"]:
        return "context_conflict"
    if job["matrix_variants"] is None:
        return "unresolved_matrix"
    if matrix_id(record["matrix"]) not in job["matrix_variants"]:
        return "matrix_mismatch"
    if record["trigger"] not in job["triggers"]:
        return "trigger_mismatch"
    age = (now - timestamp(record["completed_at"])).total_seconds()
    if age < 0:
        return "future_evidence"
    if age > max_age_days * 86400:
        return "stale_evidence"
    return None


def identity(record):
    return (
        record["repository_id"],
        record["commit_id"],
        record["workflow"],
        record["job_id"],
        matrix_id(record["matrix"]),
        record["run_id"],
        record["attempt"],
    )
