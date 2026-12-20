"""Explicit approval/reapproval and revocation over validated fresh snapshots."""

from uuid import uuid4

from ..context.fingerprint import digest
from ..drift.detector import detect
from ..models import InputError
from ..policy.loader import load_policy
from ..reporting.context_report import security_snapshot, validate_security_snapshot
from .approval_models import binding
from .approval_validator import validate_record
from .expiration import expiry, parse_time, timestamp, utc_now
from .history import event


def approve(
    snapshot: dict,
    *,
    target: str,
    store,
    workflow: str,
    job_id: str,
    reviewer: str,
    reason: str,
    expires_in: str,
    replace: str | None = None,
    confirm: bool = False,
    policy_path: str | None = None,
    clock=utc_now,
) -> dict:
    validate_security_snapshot(snapshot)
    policy = load_policy(policy_path or "approval", head=target)
    tracked = policy.get("require_dependency_tracking", False) or any(
        "dependency_manifest" in c for c in snapshot["contexts"]
    )
    fresh = security_snapshot(
        target, snapshot["repository_id"], clock=clock, track_dependencies=tracked
    )
    if (
        snapshot["analysis_status"] != "complete"
        or fresh["analysis_status"] != "complete"
    ):
        raise InputError(
            "incomplete_approval",
            "Incomplete or unsupported analysis cannot be approved.",
        )
    selected = [
        c
        for c in snapshot["contexts"]
        if (c["workflow"], c["job_id"]) == (workflow, job_id)
    ]
    current = [
        c
        for c in fresh["contexts"]
        if (c["workflow"], c["job_id"]) == (workflow, job_id)
    ]
    if (
        len(selected) != 1
        or len(current) != 1
        or selected[0]["context_fingerprint"] != current[0]["context_fingerprint"]
    ):
        raise InputError(
            "stale_snapshot",
            "Selected snapshot does not match the freshly scanned target.",
        )
    context, now = current[0], clock()
    if parse_time(snapshot["created_at"]) > now:
        raise InputError("invalid_time", "Snapshot creation is in the future.")
    record = {
        "schema_version": "1.0",
        "approval_id": str(uuid4()),
        **{
            k: context[k]
            for k in (
                "repository_id",
                "workflow",
                "job_id",
                "context_fingerprint",
                "algorithm",
                "canonicalization_version",
            )
        },
        "context": context,
        "approved_permissions": context["permissions"],
        "component_fingerprints": context["components"],
        "approved_at": timestamp(now),
        "expires_at": timestamp(expiry(now, expires_in)),
        "reviewer": reviewer,
        "reason": reason,
        "status": "active",
        "replaces": replace,
        "policy": {
            "name": policy["name"],
            "mode": policy["mode"],
            "digest": digest("policy", policy),
        },
    }
    validate_record(record)
    if target not in store.targets:
        raise InputError(
            "unsafe_store", "Approval creation requires an established target boundary."
        )
    with store.session(write=confirm) as (fd, transactions, records, _):
        matches = [
            state
            for state in records.values()
            if binding(state["record"]) == binding(record)
            and state["status"] != "replaced"
        ]
        old = records.get(replace) if replace else None
        if (
            matches
            and (not old or old not in matches)
            or replace
            and (not old or old not in matches)
        ):
            raise InputError(
                "approval_exists",
                "Select the existing approval explicitly with --replace to preserve review history.",
            )
        changes = detect(old["record"]["context"], context) if old else []
        if confirm:
            events = (
                [
                    event(
                        "REPLACED",
                        old["record"],
                        now,
                        reason,
                        replacement_id=record["approval_id"],
                    )
                ]
                if old
                else []
            )
            events.append(event("CREATED", record, now, reason, include_record=True))
            store.append(fd, transactions, events)
    return {
        "operation": "created" if confirm else "preview",
        "approval": record,
        "changes": changes,
        "limitation": "Reviewer is an unauthenticated label; an approval never overrides mandatory policy.",
    }


def revoke(store, approval_id: str, reason: str, *, clock=utc_now) -> dict:
    with store.session(write=True) as (fd, transactions, records, _):
        state = records.get(approval_id)
        if state is None or state["status"] != "active":
            raise InputError(
                "invalid_revocation", "Revocation requires an existing active approval."
            )
        item = event("REVOKED", state["record"], clock(), reason)
        store.append(fd, transactions, [item])
        return item
