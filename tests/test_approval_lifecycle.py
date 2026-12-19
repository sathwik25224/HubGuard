import copy
from datetime import timedelta

import pytest
from day4_helpers import NOW, WORKFLOW, setup_approval

from hubgrard.approvals.approval_manager import approve, revoke
from hubgrard.approvals.approval_validator import validate_record
from hubgrard.approvals.expiration import expiry, parse_time
from hubgrard.models import InputError
from hubgrard.reporting.approval_report import assess
from hubgrard.reporting.context_report import security_snapshot


def status(snapshot, store, now=NOW, **kwargs):
    return assess(snapshot, store, clock=lambda: now, **kwargs)["results"][0]


def test_valid_expiry_boundary_warning_and_revocation(tmp_path):
    _, _, store, snapshot, record = setup_approval(tmp_path)
    assert status(snapshot, store)["status"] == "VALID"
    assert not status(snapshot, store)["expires_soon"]
    assert status(snapshot, store, NOW + timedelta(days=29))["expires_soon"]
    assert status(snapshot, store, NOW + timedelta(days=30))["status"] == "EXPIRED"
    revoke(store, record["approval_id"], "Synthetic revocation", clock=lambda: NOW)
    result = status(snapshot, store, NOW + timedelta(days=30))
    assert result["status"] == "REVOKED"
    assert result["reasons"] == ["REVOKED", "EXPIRED"]
    with pytest.raises(InputError):
        revoke(store, record["approval_id"], "again", clock=lambda: NOW)


def test_context_reapproval_preserves_history(tmp_path):
    root, file, store, snapshot, old = setup_approval(tmp_path)
    original = (store.path / "000001.json").read_bytes()
    file.write_text(WORKFLOW + "      - uses: example/synthetic-action@v1\n")
    fresh = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    assert status(fresh, store)["status"] == "CONTEXT_CHANGED"
    options = dict(
        target=str(root),
        store=store,
        workflow=old["workflow"],
        job_id="release",
        reviewer="New synthetic reviewer",
        reason="Reviewed synthetic change",
        expires_in="7d",
        clock=lambda: NOW,
    )
    with pytest.raises(InputError):
        approve(snapshot, **options, confirm=True)
    with pytest.raises(InputError):
        approve(fresh, **options, confirm=True)
    preview = approve(fresh, **options, replace=old["approval_id"])
    assert preview["operation"] == "preview" and preview["changes"]
    assert len(list(store.path.iterdir())) == 1
    new = approve(fresh, **options, replace=old["approval_id"], confirm=True)[
        "approval"
    ]
    assert new["approval_id"] != old["approval_id"]
    assert status(fresh, store)["status"] == "VALID"
    records, history = store.load()
    assert records[old["approval_id"]]["replacement_id"] == new["approval_id"]
    assert [e["type"] for e in history] == ["CREATED", "REPLACED", "CREATED"]
    assert (store.path / "000001.json").read_bytes() == original


def test_observations_opt_in_and_deduplicated(tmp_path):
    root, file, store, _, _ = setup_approval(tmp_path)
    file.write_text(
        WORKFLOW.replace("contents: write", "contents: read").replace(
            "ubuntu-latest", "windows-latest"
        )
    )
    fresh = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    result = status(fresh, store, NOW + timedelta(days=30))
    assert set(result["reasons"]) == {
        "EXPIRED",
        "PERMISSION_CHANGED",
        "CONTEXT_CHANGED",
    }
    assert len(store.load()[1]) == 1
    status(fresh, store, NOW + timedelta(days=30), record_observations=True)
    assert len(store.load()[1]) == 5
    status(fresh, store, NOW + timedelta(days=30), record_observations=True)
    assert len(store.load()[1]) == 5


def test_binding_removed_and_incomplete(tmp_path):
    root, file, store, snapshot, _ = setup_approval(tmp_path)
    other = security_snapshot(str(root), "other/project", clock=lambda: NOW)
    assert status(other, store)["status"] == "UNAPPROVED"
    file.rename(file.with_name("other.yml"))
    renamed = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    states = assess(renamed, store, clock=lambda: NOW)["results"]
    assert {r["status"] for r in states} == {"UNAPPROVED", "REMOVED"}
    file.with_name("other.yml").write_text("on: [invalid")
    broken = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    assert status(broken, store)["status"] == "INCOMPLETE"
    assert snapshot["analysis_status"] == "complete"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("expires_at", "2025-01-01T00:00:00Z"),
        ("approved_at", "2026-02-30T00:00:00Z"),
        ("repository_id", "other/project"),
        ("workflow", ".github/workflows/other.yml"),
        ("job_id", "other"),
        ("reason", ""),
        ("reviewer", "\x1b[31m"),
        ("algorithm", "unknown"),
        ("component_fingerprints", {}),
    ],
)
def test_malformed_record(tmp_path, key, value):
    *_, record = setup_approval(tmp_path)
    bad = copy.deepcopy(record)
    bad[key] = value
    with pytest.raises(InputError):
        validate_record(bad)


@pytest.mark.parametrize("duration", ["0d", "-1d", "100000d", "forever", "1s", "3651d"])
def test_invalid_durations(duration):
    with pytest.raises(InputError):
        expiry(NOW, duration)


def test_invalid_times():
    for value in ["yesterday", "2026-1-1T00:00:00Z", "2026-01-01T00:00:00+00:00"]:
        with pytest.raises(InputError):
            parse_time(value)
