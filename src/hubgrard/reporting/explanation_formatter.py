"""Safe deterministic serialization and readable terminal advice."""

import json


def render_advice_json(report: dict) -> str:
    return (
        json.dumps(report, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False)
        + "\n"
    )


def quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def render_advice_text(report: dict) -> str:
    summary = report["summary"]
    lines = [
        "HUBGRARD — GitHub Actions Permission Intelligence",
        f"Analysis: {report['analysis_status']}; runtime access: unknown.",
        f"Findings: {summary['findings']}; manual reviews: {summary['manual_reviews']}; patch previews: {summary['patch_previews']}",
    ]
    if report["analysis_status"] == "no_workflows":
        lines.append("No workflows found; this is not a clean analysis.")
    for job in report["jobs"]:
        lines.extend(
            [
                "",
                f"Workflow: {quote(job['workflow'])}; job: {quote(job['job_id'])}",
                f"Severity: {job['severity']}; recommendation confidence: {job['recommendation_confidence']}",
                f"Recommendation: {job['recommendation']['status']}",
                job["recommendation"]["reason"],
                "Permission | Declared | Candidate | Status",
            ]
        )
        for row in job["recommendation"]["permission_analysis"]:
            lines.append(
                f"{quote(row['scope'])} | {row['declared_level']} | {row['candidate_level'] or 'unknown'} | {row['status']}"
            )
        for finding in job["findings"]:
            lines.append(
                f"Finding: {finding['rule_id']} {finding['severity']}: {finding['reason']}"
            )
        for item in job["evidence"]:
            lines.append(
                f"Evidence: {item['kind']} / {item['operation']} at line {item['source_location']['line']}"
            )
        lines.extend(
            "Explanation: " + text for text in job["deterministic_explanation"]
        )
        if job["explanation_source"] == "local_ai_advisory":
            lines.extend("Local AI advisory: " + text for text in job["explanation"])
        elif job["ai_enabled"]:
            lines.append(
                "Local AI unavailable or limited; deterministic fallback used."
            )
        impact = job["impact_analysis"]
        lines.extend(
            "Potential impact: " + text
            for text in impact["operations_potentially_affected"]
        )
        lines.extend(
            "Unresolved: " + text for text in impact["unresolved_dependencies"]
        )
        lines.extend("Validation: " + text for text in impact["manual_verification"])
        lines.append("Rollback: " + impact["rollback"])
        if job["patch_preview"]:
            lines.extend(
                [
                    "Review-only patch (zero context; filename is a placeholder):",
                    job["patch_preview"]["diff"],
                ]
            )
    for diagnostic in report["diagnostics"]:
        lines.append(
            f"Diagnostic {diagnostic['code']} ({quote(diagnostic['file'] or 'scan')}): {diagnostic['message']}"
        )
    return "\n".join(lines) + "\n"
