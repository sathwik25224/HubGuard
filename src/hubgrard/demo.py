"""Noninteractive synthetic lifecycle demonstration using only an isolated store."""

import json
import tempfile
from datetime import UTC, datetime, timedelta
from html import escape
from importlib.resources import files
from pathlib import Path

from .approvals.approval_manager import approve
from .approvals.approval_store import ApprovalStore
from .models import InputError
from .reporting.comparison_report import review
from .reporting.context_report import security_snapshot
from .reporting.html_report import render_html
from .reporting.json_report import render_review_json
from .reporting.output import write_reports


def run_demo(out: str | None = None) -> dict:
    output = (
        Path(out) if out else Path(tempfile.mkdtemp(prefix="hubgrard-demo-report-"))
    )

    def clock():
        return datetime(2026, 1, 1, tzinfo=UTC)

    stages = []
    with tempfile.TemporaryDirectory(prefix="hubgrard-synthetic-") as directory:
        root = Path(directory)
        targets = {}
        for name in ("approved", "cosmetic", "modified", "broad"):
            target = root / name
            workflow = target / ".github/workflows/release.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_bytes(
                files("hubgrard.data").joinpath(f"demo/{name}.yml").read_bytes()
            )
            targets[name] = str(target)
        approval_dir = str(root / "simulated-approvals")
        snapshot = security_snapshot(targets["approved"], "demo/project", clock=clock)
        stages.append(
            {
                "stage": "initial",
                "declared_contents": snapshot["contexts"][0]["permissions"]["contents"],
                "findings": len(
                    snapshot["analysis"]["workflows"][0]["jobs"][0]["findings"]
                ),
            }
        )
        created = approve(
            snapshot,
            target=targets["approved"],
            store=ApprovalStore(approval_dir, targets=list(targets.values())),
            workflow=".github/workflows/release.yml",
            job_id="release",
            reviewer="SIMULATED DEMO REVIEWER",
            reason="Synthetic demonstration only; not a real security approval.",
            expires_in="30d",
            confirm=True,
            clock=clock,
        )
        stages.append(
            {
                "stage": "simulated_approval",
                "approval_id": created["approval"]["approval_id"],
                "fingerprint": created["approval"]["context_fingerprint"],
                "expires_at": created["approval"]["expires_at"],
            }
        )
        reports = {}
        for name, expected in [
            ("cosmetic", "VALID"),
            ("modified", "CONTEXT_CHANGED"),
            ("broad", "PERMISSION_CHANGED"),
            ("expired", "EXPIRED"),
        ]:
            report = review(
                targets["approved"],
                targets["approved"] if name == "expired" else targets[name],
                policy_path="approval",
                repository_id="demo/project",
                approvals_path=approval_dir,
                clock=(lambda: clock() + timedelta(days=30))
                if name == "expired"
                else clock,
            )
            result = report["approval_review"]["results"][0]
            expected_decision = (
                "BLOCKED"
                if name == "broad"
                else "REVIEW_REQUIRED"
                if name in {"modified", "expired"}
                else "PASS"
            )
            valid_decision = (
                report["decision"] == expected_decision
                or name == "cosmetic"
                and report["decision"] == "PASS_WITH_WARNINGS"
            )
            if result["status"] != expected or not valid_decision:
                raise InputError(
                    "demo_failed",
                    "Synthetic lifecycle scenario did not match its expected result.",
                )
            changes = result["changes"]
            if name == "cosmetic" and (
                changes or report["summary"]["permission_increases"]
            ):
                raise InputError(
                    "demo_failed",
                    "Cosmetic change unexpectedly changed security context.",
                )
            added = sum(c["category"] == "ACTION_ADDED" for c in changes)
            if name == "modified" and (
                added != 1 or report["summary"]["permission_increases"] != 0
            ):
                raise InputError(
                    "demo_failed", "Third-party action scenario failed its assertions."
                )
            if name == "broad" and report["summary"]["permission_increases"] == 0:
                raise InputError(
                    "demo_failed", "Broad permission scenario failed its assertions."
                )
            stages.append(
                {
                    "stage": name,
                    "approval_status": result["status"],
                    "decision": report["decision"],
                    "permission_increases": report["summary"]["permission_increases"],
                    "new_actions": added,
                    "context_changes": len(changes),
                }
            )
            reports[name] = report
        dashboard = render_html(reports["modified"])
        stage_html = (
            "<section><h2>SIMULATED demonstration scenarios</h2><pre>"
            + escape(json.dumps(stages, indent=2))
            + "</pre></section>"
        )
        dashboard = dashboard.replace("</main>", stage_html + "</main>")
        outputs = {
            str(output / "review.html"): dashboard,
            str(output / "scenarios.json"): json.dumps(stages, indent=2) + "\n",
        }
        outputs.update(
            {
                str(output / (name + ".json")): render_review_json(report)
                for name, report in reports.items()
            }
        )
        write_reports(outputs, list(targets.values()))
    return {
        "status": "passed",
        "synthetic": True,
        "stages": stages,
        "dashboard": str((output / "review.html").absolute()),
        "limitations": [
            "All approvals are simulated; no real approval store was read or changed.",
            "No workflow was executed; the clock was controlled for expiry verification.",
        ],
    }
