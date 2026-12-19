"""Replay an append-only transaction journal; reject inconsistent histories."""

from uuid import uuid4

from ..models import InputError
from ..policy.schema import validate_document
from .approval_models import binding
from .approval_validator import validate_label, validate_record
from .expiration import parse_time, timestamp


def event(
    kind: str,
    record: dict,
    now,
    reason: str,
    *,
    replacement_id=None,
    fingerprint=None,
    include_record=False,
) -> dict:
    return {
        "event_id": str(uuid4()),
        "type": kind,
        "approval_id": record["approval_id"],
        "at": timestamp(now),
        "reason": reason,
        "replacement_id": replacement_id,
        "context_fingerprint": fingerprint or record["context_fingerprint"],
        "record": record if include_record else None,
        **{k: record[k] for k in ("repository_id", "workflow", "job_id")},
    }


def replay(transactions: list[dict]) -> tuple[dict, list[dict]]:
    records, events, seen = {}, [], set()
    for sequence, transaction in enumerate(transactions, 1):
        validate_document(transaction, "approval_transaction_schema.json")
        if transaction["sequence"] != sequence or not transaction["events"]:
            raise InputError("invalid_store", "Invalid journal sequence.")
        for item in transaction["events"]:
            validate_label(item["reason"])
            at = parse_time(item["at"])
            if events and at < parse_time(events[-1]["at"]):
                raise InputError(
                    "invalid_store",
                    "Approval journal timestamps must be nondecreasing.",
                )
            if item["event_id"] in seen:
                raise InputError("invalid_store", "Duplicate history event.")
            seen.add(item["event_id"])
            ident, kind = item["approval_id"], item["type"]
            if kind == "CREATED":
                record = item["record"]
                if record is None or ident in records:
                    raise InputError(
                        "invalid_store", "Duplicate or missing approval creation."
                    )
                validate_record(record)
                if (
                    record["approval_id"] != ident
                    or item["at"] != record["approved_at"]
                    or item["context_fingerprint"] != record["context_fingerprint"]
                ):
                    raise InputError("invalid_store", "Invalid creation binding.")
                records[ident] = {
                    "record": record,
                    "status": "active",
                    "replacement_id": None,
                }
            else:
                if (
                    ident not in records
                    or item["record"] is not None
                    or at < parse_time(records[ident]["record"]["approved_at"])
                ):
                    raise InputError(
                        "invalid_store", "History references an invalid approval."
                    )
                state = records[ident]
                if kind in {"REVOKED", "REPLACED"}:
                    if state["status"] == "replaced" or (
                        kind == "REVOKED" and state["status"] != "active"
                    ):
                        raise InputError(
                            "invalid_store", "Invalid approval transition."
                        )
                    state["status"] = "revoked" if kind == "REVOKED" else "replaced"
                    state["replacement_id"] = item["replacement_id"]
                if (kind == "REPLACED") != (item["replacement_id"] is not None):
                    raise InputError("invalid_store", "Invalid replacement link.")
            if binding(item) != binding(records[ident]["record"]):
                raise InputError("invalid_store", "Invalid event identity binding.")
            if kind == "CREATED" and item["replacement_id"] is not None:
                raise InputError(
                    "invalid_store",
                    "Creation events cannot replace records implicitly.",
                )
            events.append(item)
            if len(events) > 10000 or len(records) > 1000:
                raise InputError(
                    "store_limit",
                    "Approval history exceeds its record or event budget.",
                )
        active = set()
        for ident, state in records.items():
            record = state["record"]
            if state["status"] != "replaced":
                if binding(record) in active:
                    raise InputError(
                        "invalid_store",
                        "Conflicting approvals without an explicit replacement link.",
                    )
                active.add(binding(record))
            if state["status"] == "replaced":
                successor = records.get(state["replacement_id"], {}).get("record")
                if (
                    not successor
                    or successor["replaces"] != ident
                    or binding(successor) != binding(record)
                ):
                    raise InputError("invalid_store", "Broken replacement history.")
            if record["replaces"] is not None:
                predecessor = records.get(record["replaces"])
                if not predecessor or predecessor["replacement_id"] != ident:
                    raise InputError("invalid_store", "Invalid predecessor link.")
    return records, events
