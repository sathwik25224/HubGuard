"""Offline dashboard: trusted templates, autoescape, hashed CSS and no scripts."""

import base64
import hashlib
import unicodedata
from importlib.resources import files

from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup

from ..comparison.workflow_matcher import index_jobs
from ..policy.schema import validate_document
from ..risk.severity import ACTIONS, SEVERITIES, highest


def _display(value):
    if isinstance(value, str):
        return "".join(
            f"\\u{ord(c):04x}" if unicodedata.category(c) in {"Cc", "Cf", "Cs"} else c
            for c in value
        )
    if isinstance(value, list):
        return [_display(item) for item in value]
    if isinstance(value, dict):
        return {_display(key): _display(item) for key, item in value.items()}
    return value


def render_html(report: dict, *, generated_at: str | None = None) -> str:
    validate_document(
        report,
        "approval_review_schema.json"
        if report.get("schema_version") in {"4.0", "4.1", "4.2"}
        else "review_schema.json",
    )
    data = _display(report)
    from ..exposure.graph import build, validate
    from ..exposure.viewmodel import project

    exposure_data = report.get("exposure")
    if exposure_data is None:
        exposure_data = build(report["head"])
    validate(exposure_data)
    exposure = project(_display(exposure_data))
    jobs = index_jobs(data["base"]) | index_jobs(data["head"])
    groups = {
        name: [] for name in ("NEW", "RESOLVED", "UNCHANGED", "MODIFIED", "UNVERIFIED")
    }
    for change in data["finding_changes"]:
        finding = change["after"] or change["before"]
        key = (finding["file"], finding["job_id"])
        job = jobs[key]
        matches = [
            r
            for r in data["policy_results"]
            if r["status"] == "VIOLATED"
            and (r["workflow"], r["job_id"]) == key
            and r["scope"] in (None, "*", finding["scope"])
        ]
        groups[change["status"]].append(
            {
                "finding": finding,
                "job": job,
                "severity": highest(
                    [r["severity"] for r in matches]
                    or ["MEDIUM" if finding["rule_id"] == "PG001" else "LOW"],
                    SEVERITIES,
                ),
                "action": highest([r["action"] for r in matches], ACTIONS),
            }
        )
    return _render(
        "dashboard.html",
        report=data,
        exposure=exposure,
        groups=groups,
        generated_at=_display(generated_at or "Not recorded · deterministic report"),
        changes=[
            c
            for c in data["permission_changes"]
            if c["change_type"] != "PERMISSION_UNCHANGED"
        ],
        improvements=[
            c
            for c in data["permission_changes"]
            if c["change_type"] == "PERMISSION_REDUCED"
            or c["change_type"] == "PERMISSION_REMOVED"
            and c["previous_access"] in {"read", "write"}
        ],
    )


def render_exposure(report: dict) -> str:
    from ..exposure.graph import validate
    from ..exposure.viewmodel import project

    validate(report)
    return _render("exposure_page.html", exposure=project(_display(report)))


def _render(template: str, **context) -> str:
    css = (
        files("hubgrard.dashboard")
        .joinpath("static/styles.css")
        .read_text(encoding="utf-8")
    )
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode("ascii")
    environment = Environment(
        loader=PackageLoader("hubgrard.dashboard", "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    # Only packaged, trusted CSS is marked as markup. Report data is always escaped.
    return (
        environment.get_template(template).render(
            **context,
            css=Markup(css),  # nosec B704
            css_hash=digest,
        )
        + "\n"
    )
