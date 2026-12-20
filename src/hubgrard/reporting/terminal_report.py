"""Plain CI-friendly text; every untrusted string is ASCII-escaped."""

import json


def q(value: str | None) -> str:
    return json.dumps(value, ensure_ascii=True)


def render_terminal(report: dict) -> str:
    lines = [
        "Hubgrard security review",
        f"Decision: {report['decision']}",
        f"Policy: {q(report['policy']['name'])}; mode: {report['policy']['mode']}; enforced: {report['policy']['enforced']}",
    ]
    lines += ["Reason: " + r for r in report["decision_reasons"]]
    lines += [f"{key}: {value}" for key, value in report["summary"].items()]
    for change in report["permission_changes"]:
        if change["change_type"] != "PERMISSION_UNCHANGED":
            lines.append(
                f"{q(change['workflow'])} job={q(change['job_id'])} {q(change['scope'])}: {q(change['previous_access'])} -> {q(change['current_access'])}; {change['change_type']}; {change['severity']}; {change['policy_action']}"
            )
    for finding in report["finding_changes"]:
        item = finding["after"] or finding["before"]
        lines.append(
            f"Finding {finding['status']}: {item['rule_id']} {q(item['file'])} job={q(item['job_id'])} scope={q(item['scope'])}"
        )
    for change in report["trigger_changes"]:
        lines.append(
            f"Context changed: {q(change['workflow'])} job={q(change['job_id'])}; {', '.join(change['changed_fields'])}"
        )
    for result in report["policy_results"]:
        if result["status"] == "VIOLATED":
            lines.append(
                f"Policy {q(result['rule_id'])}: {result['action']} {result['severity']}; {q(result['workflow'])} job={q(result['job_id'])}; {result['reason']}"
            )
    for diagnostic in report["diagnostics"]:
        lines.append(
            f"Diagnostic {diagnostic['code']}: {q(diagnostic['file'])}: {diagnostic['message']}"
        )
    if "approval_review" in report:
        for item in report["approval_review"]["results"]:
            lines.append(
                f"Approval {item['status']}: {q(item['workflow'])} job={q(item['job_id'])}; reasons={q(', '.join(item['reasons']))}; expires={q(item['expires_at'])}"
            )
            for change in item["changes"]:
                lines.append(f"  {change['category']}: {change['reason']}")
                for dependency in change.get("dependency_changes", []):
                    lines.append(
                        f"  Dependency {dependency['change_type']}: {q(dependency['path'])}; path={q(' -> '.join(dependency['explanatory_path']))}"
                    )
    if "dependency_review" in report:
        for change in report["dependency_review"]["changes"]:
            lines.append(
                f"Dependency {change['change_type']}: {q(change['workflow'])} job={q(change['job_id'])} file={q(change['path'])}; path={q(' -> '.join(change['explanatory_path']))}; affected={q(', '.join(change['affected_permissions']))}; other_paths={change['other_shortest_paths']}"
            )
        for manifest in report["dependency_review"]["head"]:
            for issue in manifest["issues"]:
                lines.append(
                    f"Dependency issue: {q(manifest['workflow'])} job={q(manifest['job_id'])}; {q(issue)}"
                )
    lines += ["Limitation: " + item for item in report["limitations"]]
    return "\n".join(lines) + "\n"
