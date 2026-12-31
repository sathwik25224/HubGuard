"""Safe standalone usage views, reusing the offline dashboard renderer."""

import json

from .html_report import _display, _render


def render(report: dict, format: str) -> str:
    if format == "json":
        return (
            json.dumps(
                report, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False
            )
            + "\n"
        )
    if format == "html":
        return _render("usage.html", report=_display(report))
    lines = [
        f"Hubgrard usage: {report['analysis_status']}; advisory only; scan decisions unchanged.",
        "Imported evidence does not establish current runtime access.",
        "Records: "
        + ", ".join(f"{key}={value}" for key, value in report["summary"].items()),
        "Workflow / job | Scope | Declared | Observed | Coverage",
    ]
    for job in report["jobs"]:
        label = json.dumps([job["workflow"], job["job_id"]], ensure_ascii=True)
        for row in job["scopes"]:
            lines.append(
                f"{label} | {row['scope']} | {row['declared_level']} | {row['state']} | {row['coverage']}"
            )
        coverage = job["coverage"]
        lines.append(
            "  Coverage: " + json.dumps(coverage, sort_keys=True, ensure_ascii=True)
        )
        for guidance in sorted(
            {s for row in job["scopes"] for s in row["suggested_manual_verification"]}
        ):
            lines.append("  " + guidance)
    for kind in ("rejected", "quarantined"):
        for entry in report[kind]:
            lines.append(
                f"  {kind}: import {entry['import_index']}, record {entry['record_index']}: {entry['reason']}"
            )
    return "\n".join(lines + report["limitations"]) + "\n"
