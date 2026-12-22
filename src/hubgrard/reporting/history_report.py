"""Closed history reports with deterministic JSON and a bounded offline timeline."""

import json

from ..models import InputError
from ..policy.schema import validate_document
from .html_report import _display, _render


def validate(report):
    validate_document(report, "history_schema.json")
    commits = report["commits"]
    ids = [c["commit_id"] for c in commits]
    if not ids or len(ids) != len(set(ids)) or ids[-1] != report["resolved_ref"]:
        raise InputError(
            "invalid_history", "History commit identities are inconsistent."
        )
    for i, commit in enumerate(commits):
        if i and commit["parent_id"] != ids[i - 1]:
            raise InputError(
                "invalid_history", "Timeline does not follow first parents."
            )
        if commit["analysis_status"] != "complete" and (
            commit["events"] or commit["dependency_changes"]
        ):
            raise InputError(
                "invalid_history",
                "Incomplete comparisons cannot assert historical changes.",
            )
        for event in [*commit["events"], *commit["dependency_changes"]]:
            if any(
                event[k] != commit[k] for k in ("commit_id", "timestamp", "parent_id")
            ):
                raise InputError(
                    "invalid_history",
                    "Event metadata differs from its containing commit.",
                )
    expected = {
        "commits": len(commits),
        "events": sum(len(c["events"]) for c in commits),
        "dependency_changes": sum(len(c["dependency_changes"]) for c in commits),
        "gaps": sum(c["analysis_status"] != "complete" for c in commits),
        "open_grants": len(report["open_grants"]),
    }
    if any(report["summary"][k] != v for k, v in expected.items()):
        raise InputError("invalid_history", "History totals are inconsistent.")


def render(report, format="json"):
    validate(report)
    if format == "json":
        output = (
            json.dumps(
                report, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False
            )
            + "\n"
        )
    elif format == "html":
        display = _display(report)
        # Keep latest 100 commits; JSON retains the full bounded history.
        rows = [
            dict(
                c,
                events=c["events"][:200],
                omitted_events=max(0, len(c["events"]) - 200),
                dependency_changes=c["dependency_changes"][:100],
                omitted_dependencies=max(0, len(c["dependency_changes"]) - 100),
            )
            for c in display["commits"][-100:]
        ]
        output = _render(
            "history.html",
            report=display,
            commits=rows,
            omitted_commits=max(0, len(display["commits"]) - 100),
            open_grants=display["open_grants"][:200],
            omitted_grants=max(0, len(display["open_grants"]) - 200),
        )
    else:
        raise InputError("history_format", "Unsupported history report format.")
    if len(output.encode("utf-8")) > 64 * 1024 * 1024:
        raise InputError(
            "history_report_limit", "History output exceeds its 64 MiB limit."
        )
    return output
