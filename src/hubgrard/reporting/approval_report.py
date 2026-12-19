"""Approval assessment is read-only unless observation persistence is requested."""

from datetime import timedelta

from ..approvals.approval_models import STATES, binding
from ..approvals.expiration import parse_time, timestamp, utc_now
from ..approvals.history import event
from ..context.context_models import LIMITATIONS
from ..drift.detector import detect
from ..models import InputError
from .context_report import validate_security_snapshot


def assess(
    snapshot: dict,
    store,
    *,
    warning_days: int = 7,
    clock=utc_now,
    record_observations: bool = False,
) -> dict:
    validate_security_snapshot(snapshot)
    if not 0 <= warning_days <= 3650:
        raise InputError(
            "invalid_warning", "Expiry warning days must be between 0 and 3650."
        )
    now, results, pending = clock(), [], []
    with store.session(write=record_observations) as (
        fd,
        transactions,
        records,
        history,
    ):
        if any(
            parse_time(s["record"]["approved_at"]) > now for s in records.values()
        ) or any(parse_time(e["at"]) > now for e in history):
            raise InputError(
                "invalid_record", "Approval history contains future timestamps."
            )
        bound = {}
        for state in records.values():
            if (
                state["record"]["repository_id"] == snapshot["repository_id"]
                and state["status"] != "replaced"
            ):
                bound[binding(state["record"])] = state
        current = {binding(c): c for c in snapshot["contexts"]}
        complete = snapshot["analysis_status"] == "complete"
        for key in sorted(set(current) | set(bound)):
            context, state = current.get(key), bound.get(key)
            record = state["record"] if state else None
            reasons, changes = [], []
            sensitive = bool(context and "write" in context["permissions"].values())
            if not complete or context and context["analysis_status"] != "complete":
                reasons.append("INCOMPLETE")
            elif context is None:
                reasons.append("REMOVED")
            elif record is None:
                if sensitive:
                    reasons.append("UNAPPROVED")
            else:
                if state["status"] == "revoked":
                    reasons.append("REVOKED")
                if now >= parse_time(record["expires_at"]):
                    reasons.append("EXPIRED")
                changes = detect(record["context"], context)
                if any(c["component"] == "permissions" for c in changes):
                    reasons.append("PERMISSION_CHANGED")
                if any(c["component"] != "permissions" for c in changes):
                    reasons.append("CONTEXT_CHANGED")
            status = reasons[0] if reasons else "VALID" if record else "UNAPPROVED"
            required = sensitive or record is not None
            if not required and complete:
                continue
            results.append(
                {
                    "repository_id": key[0],
                    "workflow": key[1],
                    "job_id": key[2],
                    "status": status,
                    "reasons": reasons,
                    "sensitive": sensitive,
                    "approval_required": required,
                    "approval_id": record["approval_id"] if record else None,
                    "reviewer": record["reviewer"] if record else None,
                    "reason": record["reason"] if record else None,
                    "expires_at": record["expires_at"] if record else None,
                    "remaining_seconds": max(
                        0, int((parse_time(record["expires_at"]) - now).total_seconds())
                    )
                    if record
                    else None,
                    "expires_soon": bool(
                        record
                        and now
                        < parse_time(record["expires_at"])
                        <= now + timedelta(days=warning_days)
                    ),
                    "changes": changes,
                    "permissions": context["permissions"]
                    if context
                    else record["approved_permissions"],
                    "context_fingerprint": context["context_fingerprint"]
                    if context
                    else None,
                }
            )
            if record and context and context["analysis_status"] == "complete":
                kinds = {
                    "EXPIRED": "EXPIRED_OBSERVED",
                    "CONTEXT_CHANGED": "CONTEXT_CHANGE_OBSERVED",
                    "PERMISSION_CHANGED": "PERMISSION_CHANGE_OBSERVED",
                }
                observations = [kinds[r] for r in reasons if r in kinds]
                if observations:
                    observations.append("REVIEW_REQUESTED")
                for kind in observations:
                    fingerprint = context["context_fingerprint"]
                    if not any(
                        e["approval_id"] == record["approval_id"]
                        and e["type"] == kind
                        and e["context_fingerprint"] == fingerprint
                        for e in history
                    ):
                        pending.append(
                            event(
                                kind,
                                record,
                                now,
                                "Observed static approval review condition.",
                                fingerprint=fingerprint,
                            )
                        )
        if record_observations and pending:
            store.append(fd, transactions, pending)
            history = history + pending
    return {
        "repository_id": snapshot["repository_id"],
        "evaluated_at": timestamp(now),
        "analysis_status": "complete" if complete else "incomplete",
        "warning_days": warning_days,
        "summary": {name: sum(r["status"] == name for r in results) for name in STATES},
        "results": results,
        "history": [
            {k: v for k, v in item.items() if k != "record"}
            for item in history
            if records[item["approval_id"]]["record"]["repository_id"]
            == snapshot["repository_id"]
        ],
        "limitations": LIMITATIONS,
    }
