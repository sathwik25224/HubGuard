from datetime import UTC, datetime
from pathlib import Path

from hubgrard.approvals.approval_manager import approve
from hubgrard.approvals.approval_store import ApprovalStore
from hubgrard.reporting.context_report import security_snapshot

WORKFLOW = Path("src/hubgrard/data/demo/approved.yml").read_text()
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_repo(tmp_path, content=WORKFLOW, name="repo"):
    root = tmp_path / name
    file = root / ".github/workflows/release.yml"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content)
    return root, file


def context(tmp_path, content=WORKFLOW, name="repo"):
    root, _ = make_repo(tmp_path, content, name)
    return security_snapshot(str(root), "demo/project", clock=lambda: NOW)["contexts"][
        0
    ]


def setup_approval(tmp_path, content=WORKFLOW, **kwargs):
    root, file = make_repo(tmp_path, content)
    store = ApprovalStore(str(tmp_path / "store"), targets=[str(root)])
    snapshot = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    result = approve(
        snapshot,
        target=str(root),
        store=store,
        workflow=".github/workflows/release.yml",
        job_id="release",
        reviewer="Synthetic reviewer",
        reason="Synthetic test approval",
        expires_in="30d",
        confirm=True,
        clock=lambda: NOW,
        **kwargs,
    )
    return root, file, store, snapshot, result["approval"]
