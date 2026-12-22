"""First-parent retrospective reviews under one trusted current policy."""

import json

# Imported solely to translate the bounded reader process timeout into InputError.
import subprocess  # nosec B404

from .. import __version__
from ..comparison.change_classifier import compare_snapshots
from ..comparison.normalizer import stable_id
from ..comparison.workflow_matcher import index_jobs
from ..dependencies.manifest import compare as dependency_compare
from ..models import InputError
from ..policy.approval_rules import RULES
from ..policy.decisions import EXIT_CODES, decide
from ..policy.engine import MAX_POLICY_RESULTS, evaluate_policy
from ..policy.loader import load_policy
from ..reporting.comparison_report import empty_snapshot
from .cache import PARSER_VERSION, AnalysisCache
from .events import OpenGrants, event_rows
from .reader import MAX_COMMITS, Reader

MAX_EVENTS = 20000
LIMITATIONS = [
    "Retrospective evaluation under today's scanner and trusted policy, not historical policy decisions.",
    "Committed declarations only; runtime access and author intent remain unknown.",
    "First-parent traversal order is retained even if commit timestamps are skewed.",
    "Merge differences are against the first parent; the original branch introduction may be earlier.",
    "Renames are conservative removals/additions; no identity continuity is inferred.",
    "Gaps do not establish introductions, resolutions or continuous exposure.",
    "Commit timestamps are untrusted Git metadata, not authenticated introduction dates.",
]


def matches(row, workflow, job, scope):
    return all(
        selected is None or row.get(field) == selected
        for field, selected in [
            ("workflow", workflow),
            ("job_id", job),
            ("scope", scope),
        ]
    )


def history(
    path,
    *,
    last=100,
    ref="HEAD",
    policy_path=None,
    workflow=None,
    job=None,
    scope=None,
    track_dependencies=False,
):
    if type(last) is not int or not 1 <= last <= MAX_COMMITS:
        raise InputError(
            "history_count", f"History count must be between 1 and {MAX_COMMITS}."
        )
    policy = load_policy(policy_path, head=path)
    if policy.get("require_dependency_tracking", False) or any(
        r["enabled"] and r["type"] in RULES for r in policy["rules"]
    ):
        raise InputError(
            "history_approval_policy",
            "Approval-aware policies require live identity/store verification and are unsupported for retrospective history.",
        )
    policy_id = stable_id("history-policy", policy)
    reader = Reader(path)
    try:
        resolved = reader.resolve(ref)
        selected, baseline, boundary = [], None, "true_root"
        oid = resolved
        while len(selected) < last:
            reader.check()
            current = reader.commit(oid)
            selected.append(current)
            if current.oid in reader.shallow:
                boundary = "shallow"
                break
            if not current.parents:
                break
            oid = current.parents[0]
            try:
                parent = reader.commit(oid)
            except InputError as exc:
                if exc.code == "missing_object":
                    boundary = "missing_parent"
                    break
                raise
            if len(selected) == last:
                baseline, boundary = parent, "range_limit"
        cache, open_grants = AnalysisCache(), OpenGrants()
        diagnostics = []

        def snapshot(commit):
            try:
                return cache.snapshot(reader, commit, policy_id, track_dependencies)
            except InputError as exc:
                diagnostics.append(
                    {"code": exc.code, "message": exc.message, "commit_id": commit.oid}
                )
                return empty_snapshot(False)

        prior = (
            snapshot(baseline) if baseline else empty_snapshot(boundary == "true_root")
        )
        if baseline:
            open_grants.observe(prior, baseline, initial=True)
        elif boundary == "true_root":
            open_grants.latest_complete = True
        timeline = []
        total_events = report_bytes = 0
        for commit in reversed(selected):
            reader.check()
            head = snapshot(commit)
            changes = compare_snapshots(prior, head)
            complete = changes["analysis_status"] == "complete"
            results, events, dep_changes = [], [], []
            if complete:
                events = event_rows(changes, prior, head, commit)
                try:
                    results = evaluate_policy(policy, prior.data, head.data, changes)
                    if track_dependencies:
                        dep_changes = dependency_compare(
                            prior.dependency_manifests, head.dependency_manifests
                        )["changes"]
                        affected = sorted(
                            {
                                (c["workflow"], c["job_id"])
                                for c in dep_changes
                                if c["affected_permissions"]
                            }
                        )
                        results.extend(
                            {
                                "rule_id": "HG-DEPENDENCY-CHANGE",
                                "rule_name": "Changed privileged job dependency",
                                "workflow": w,
                                "job_id": j,
                                "scope": None,
                                "status": "VIOLATED",
                                "severity": "MEDIUM",
                                "action": "REVIEW",
                                "reason": "Referenced local file evidence changed; review the affected declared capabilities.",
                            }
                            for w, j in affected
                        )
                        if len(results) > MAX_POLICY_RESULTS:
                            raise InputError(
                                "policy_result_limit",
                                "Policy evaluation exceeds its result budget.",
                            )
                except InputError as exc:
                    complete = False
                    diagnostics.append(
                        {
                            "code": exc.code,
                            "message": exc.message,
                            "commit_id": commit.oid,
                        }
                    )
            if not complete:
                events, dep_changes, results = [], [], []
            warnings = any(j["unresolved"] for j in index_jobs(head.data).values())
            decision, reasons = decide(
                complete, results, policy["mode"] == "audit", warnings
            )
            events = [e for e in events if matches(e, workflow, job, scope)]
            dep_changes = [
                c
                for c in dep_changes
                if matches(c, workflow, job, None)
                and (scope is None or scope in c["affected_permissions"])
            ]
            dep_changes = [
                dict(
                    c,
                    commit_id=commit.oid,
                    timestamp=commit.timestamp,
                    parent_id=commit.parents[0] if commit.parents else None,
                    evidence="Digest-only committed dependency comparison; execution and token use are unknown.",
                )
                for c in dep_changes
            ]
            total_events += len(events) + len(dep_changes)
            if total_events > MAX_EVENTS:
                raise InputError(
                    "history_event_limit",
                    "History exceeds 20,000 event rows; narrow the range.",
                )
            # A policy failure also breaks asserted continuity across this comparison.
            if not complete:
                open_grants.latest_complete = False
            open_grants.observe(
                head,
                commit,
                compared=complete,
                verified_changes={
                    (e["workflow"], e["job_id"], e["scope"])
                    for e in event_rows(changes, prior, head, commit)
                    if e["change_type"]
                    not in ("PERMISSION_UNKNOWN", "UNKNOWN_TO_EXPLICIT_WRITE")
                }
                if complete
                else set(),
            )
            timeline.append(
                {
                    "commit_id": commit.oid,
                    "timestamp": commit.timestamp,
                    "parent_id": commit.parents[0] if commit.parents else None,
                    "parent_count": len(commit.parents),
                    "comparison_basis": "first_parent"
                    if commit.parents
                    else "empty_tree",
                    "analysis_status": "complete" if complete else "incomplete",
                    "snapshot_status": head.data["analysis_status"],
                    "source_status": head.data["source_status"],
                    "decision": decision,
                    "reasons": reasons,
                    "events": events,
                    "dependency_changes": dep_changes,
                    "policy_results": results,
                    "diagnostics": head.data["diagnostics"],
                    "gap": None
                    if complete
                    else "Comparison unavailable; declarations are present at earliest available snapshot, not proven introductions or resolutions.",
                }
            )
            report_bytes += len(json.dumps(timeline[-1], ensure_ascii=True))
            if report_bytes > 32 * 1024 * 1024:
                raise InputError(
                    "history_report_limit",
                    "History report exceeds its 32 MiB budget; narrow the range.",
                )
            prior = head
        is_complete = (
            all(c["analysis_status"] == "complete" for c in timeline)
            and not diagnostics
        )
        exit_code = max([EXIT_CODES[c["decision"]] for c in timeline] or [2])
        if not is_complete:
            exit_code = 2
        if (
            all(c["source_status"] == "no_workflows" for c in timeline)
            and not total_events
        ):
            exit_code = 2
        unknown_count = sum(
            level == "unknown"
            for body in index_jobs(prior.data).values()
            for level in body["permissions"].values()
        )
        current = [r for r in open_grants.rows() if matches(r, workflow, job, scope)]
        result = {
            "schema_version": "1.0",
            "report_type": "history",
            "scanner_version": __version__,
            "evaluation": "retrospective_current_rules",
            "parser_version": PARSER_VERSION,
            "resolved_ref": resolved,
            "requested_count": last,
            "order": "first_parent_oldest_to_newest",
            "boundary": {
                "kind": boundary,
                "baseline_commit_id": baseline.oid if baseline else None,
                "baseline_timestamp": baseline.timestamp if baseline else None,
            },
            "analysis_status": "complete" if is_complete else "incomplete",
            "exit_code": exit_code,
            "policy": {
                "name": policy["name"],
                "mode": policy["mode"],
                "fingerprint": policy_id,
            },
            "filters": {"workflow": workflow, "job": job, "scope": scope},
            "commits": timeline,
            "open_grants": current,
            "open_grants_status": "complete"
            if open_grants.latest_complete and not unknown_count
            else "unknown",
            "summary": {
                "commits": len(timeline),
                "events": sum(len(c["events"]) for c in timeline),
                "dependency_changes": sum(
                    len(c["dependency_changes"]) for c in timeline
                ),
                "gaps": sum(c["analysis_status"] != "complete" for c in timeline),
                "open_grants": len(current),
                "unknown_permissions": unknown_count,
            },
            "cache": {"workflow_analyses": cache.misses, "workflow_reuses": cache.hits},
            "diagnostics": diagnostics,
            "limitations": LIMITATIONS,
        }
        from ..reporting.history_report import validate

        validate(result)
        return result
    except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired):
        raise InputError(
            "history_read_error",
            "Historical objects or metadata could not be read safely.",
        ) from None
    finally:
        reader.close()
