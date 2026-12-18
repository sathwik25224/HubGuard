"""Coordinate pure comparison functions with explicit incomplete-state handling."""

from ..models import InputError
from .finding_diff import finding_changes
from .permission_diff import permission_changes
from .snapshot import Snapshot, validate_snapshot
from .trigger_diff import trigger_changes
from .workflow_matcher import structure_changes


def compare_snapshots(base: Snapshot, head: Snapshot) -> dict:
    validate_snapshot(base.data)
    validate_snapshot(head.data)
    if (
        base.data["catalog_version"] != head.data["catalog_version"]
        or base.data["scanner_version"] != head.data["scanner_version"]
    ):
        raise InputError(
            "incompatible_snapshot",
            "Snapshots must use the same scanner and catalog versions.",
        )
    complete = (
        base.data["analysis_status"] == head.data["analysis_status"] == "complete"
    )
    return {
        "analysis_status": "complete" if complete else "incomplete",
        "structure_changes": structure_changes(base.data, head.data)
        if complete
        else [],
        "permission_changes": permission_changes(base.data, head.data)
        if complete
        else [],
        "finding_changes": finding_changes(base.data, head.data),
        "trigger_changes": trigger_changes(base, head) if complete else [],
    }
