import copy
import fcntl
import json
import os
from uuid import uuid4

import pytest
from day4_helpers import NOW, WORKFLOW, make_repo, setup_approval

from hubgrard.approvals.approval_manager import approve
from hubgrard.approvals.approval_store import ApprovalStore, read_file
from hubgrard.approvals.history import event
from hubgrard.models import InputError
from hubgrard.reporting.comparison_report import review
from hubgrard.reporting.context_report import (
    security_snapshot,
    validate_security_snapshot,
)
from hubgrard.reporting.html_report import render_html


@pytest.mark.parametrize(
    "mode",
    [
        "symlink",
        "traversal",
        "inside",
        "mode",
        "fifo",
        "file_symlink",
        "hardlink",
        "duplicate",
        "oversized",
        "gap",
    ],
)
def test_unsafe_store_rejected(tmp_path, mode):
    root, _, store, _, _ = setup_approval(tmp_path)
    path = store.path
    journal = path / "000001.json"
    if mode == "symlink":
        link = tmp_path / "link"
        link.symlink_to(path, target_is_directory=True)
        store = ApprovalStore(str(link), targets=[str(root)])
    elif mode == "traversal":
        store = ApprovalStore(str(path / ".." / "store"), targets=[str(root)])
    elif mode == "inside":
        store = ApprovalStore(str(root / "approvals"), targets=[str(root)])
    elif mode == "mode":
        path.chmod(0o755)
    elif mode == "fifo":
        journal.unlink()
        os.mkfifo(journal, 0o600)
    elif mode == "file_symlink":
        journal.unlink()
        journal.symlink_to(tmp_path / "missing")
    elif mode == "hardlink":
        os.link(journal, tmp_path / "linked")
    elif mode == "duplicate":
        journal.write_text('{"schema_version":"1.0","schema_version":"1.0"}')
    elif mode == "oversized":
        journal.write_bytes(b" " * (256 * 1024 + 1))
    elif mode == "gap":
        journal.rename(path / "000002.json")
    with pytest.raises(InputError):
        store.load()
    assert not (root / "approvals").exists()


def test_lock_conflict_and_conflicting_approval(tmp_path):
    _, _, store, _, record = setup_approval(tmp_path)
    fd = os.open(store.path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(InputError):
            store.load()
    finally:
        os.close(fd)
    copied = copy.deepcopy(record)
    copied["approval_id"] = str(uuid4())
    with store.session(write=True) as (fd, transactions, _, _):
        with pytest.raises(InputError):
            store.append(
                fd,
                transactions,
                [
                    event(
                        "CREATED",
                        copied,
                        NOW,
                        "Synthetic conflict",
                        include_record=True,
                    )
                ],
            )
    assert len(list(store.path.iterdir())) == 1


def test_atomic_write_failure_keeps_previous_records(tmp_path, monkeypatch):
    _, _, store, _, record = setup_approval(tmp_path)
    original = (store.path / "000001.json").read_bytes()

    def fail(*args, **kwargs):
        raise OSError("SENSITIVE_SENTINEL")

    monkeypatch.setattr(os, "link", fail)
    with pytest.raises(InputError, match="unsafe"):
        with store.session(write=True) as (fd, transactions, _, _):
            store.append(
                fd, transactions, [event("REVOKED", record, NOW, "Synthetic test")]
            )
    assert (store.path / "000001.json").read_bytes() == original
    assert len(list(store.path.iterdir())) == 1


def test_snapshot_read_bounds_and_links(tmp_path):
    path = tmp_path / "input.json"
    path.write_bytes(b"{}")
    assert read_file(str(path)) == b"{}"
    with pytest.raises(InputError):
        read_file(str(path), 1)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(InputError):
        read_file(str(link))
    path.unlink()
    os.mkfifo(path)
    with pytest.raises(InputError):
        read_file(str(path))


def test_unknown_snapshot_schema_and_cross_binding(tmp_path):
    _, _, _, snapshot, _ = setup_approval(tmp_path)
    for key, value in [
        ("schema_version", "99"),
        ("repository_id", "other/project"),
        ("analysis_status", "incomplete"),
    ]:
        bad = copy.deepcopy(snapshot)
        bad[key] = value
        with pytest.raises(InputError):
            validate_security_snapshot(bad)


def test_incomplete_cannot_approve(tmp_path):
    root, _ = make_repo(
        tmp_path,
        WORKFLOW.replace("    environment:", "    unknown: true\n    environment:"),
    )
    store = ApprovalStore(str(tmp_path / "store"), targets=[str(root)])
    snapshot = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    with pytest.raises(InputError):
        approve(
            snapshot,
            target=str(root),
            store=store,
            workflow=".github/workflows/release.yml",
            job_id="release",
            reviewer="Test",
            reason="Test",
            expires_in="1d",
            confirm=True,
            clock=lambda: NOW,
        )
    assert not store.path.exists()


def test_secret_sentinels_do_not_enter_snapshot_approval_or_dashboard(tmp_path):
    content = (
        WORKFLOW
        + "      - run: echo PRIVATE_SCRIPT_SENTINEL\n        env: {TOKEN: PRIVATE_ENV_SENTINEL}\n      - uses: example/tool@v1\n        with: {token: PRIVATE_INPUT_SENTINEL}\n"
    )
    root, _, store, snapshot, record = setup_approval(tmp_path, content)
    report = review(
        None,
        str(root),
        repository_id="demo/project",
        approvals_path=str(store.path),
        clock=lambda: NOW,
    )
    outputs = (
        json.dumps([snapshot, record, report])
        + render_html(report)
        + (store.path / "000001.json").read_text()
    )
    for sentinel in [
        "PRIVATE_SCRIPT_SENTINEL",
        "PRIVATE_ENV_SENTINEL",
        "PRIVATE_INPUT_SENTINEL",
    ]:
        assert sentinel not in outputs
    assert str(root) not in outputs


def test_html_escapes_reviewer_and_reason(tmp_path):
    root, file, store, snapshot, record = setup_approval(tmp_path)
    path = store.path / "000001.json"
    tx = json.loads(path.read_text())
    tx["events"][0]["record"]["reviewer"] = "<script>alert(1)</script>"
    tx["events"][0]["record"]["reason"] = "<img src=x onerror=alert(1)>"
    path.write_text(json.dumps(tx))
    report = review(
        None,
        str(root),
        repository_id="demo/project",
        approvals_path=str(store.path),
        clock=lambda: NOW,
    )
    html = render_html(report)
    assert "<script>" not in html and "<img src=" not in html
    assert "&lt;script&gt;" in html


def test_invalid_store_never_falls_back_to_pass(tmp_path):
    root, _, store, _, _ = setup_approval(tmp_path)
    (store.path / "000001.json").write_text("{}")
    report = review(
        None,
        str(root),
        repository_id="demo/project",
        approvals_path=str(store.path),
        mode="audit",
        clock=lambda: NOW,
    )
    assert report["decision"] == "INCOMPLETE"
    assert report["approval_review"]["summary"]["INVALID_RECORD"] == 1
