import copy
from datetime import timedelta
from uuid import uuid4

import pytest
from day4_helpers import NOW, WORKFLOW, make_repo, setup_approval

from hubgrard.approvals.approval_manager import approve
from hubgrard.approvals.expiration import timestamp
from hubgrard.approvals.history import event, replay
from hubgrard.models import InputError
from hubgrard.reporting.approval_report import assess
from hubgrard.reporting.context_report import security_snapshot


@pytest.mark.parametrize(
    "mutation",
    [
        "sequence",
        "empty",
        "missing_record",
        "event_id",
        "record_id",
        "binding",
        "replacement",
        "predecessor",
        "unknown_record",
        "record_on_revoke",
        "old_time",
        "future_time",
        "double_revoke",
        "missing_successor",
    ],
)
def test_malformed_history_transitions(tmp_path, mutation):
    _, _, store, snapshot, record = setup_approval(tmp_path)
    with store.session() as (_, transactions, _, _):
        history = copy.deepcopy(transactions)
    first = history[0]["events"][0]
    if mutation == "sequence":
        history[0]["sequence"] = 2
    elif mutation == "empty":
        history[0]["events"] = []
    elif mutation == "missing_record":
        first["record"] = None
    elif mutation == "event_id":
        history[0]["events"].append(copy.deepcopy(first))
    elif mutation == "record_id":
        first["record"]["approval_id"] = str(uuid4())
    elif mutation == "binding":
        first["repository_id"] = "other/project"
    elif mutation == "replacement":
        first["replacement_id"] = str(uuid4())
    elif mutation == "predecessor":
        first["record"]["replaces"] = str(uuid4())
    else:
        revoke = event("REVOKED", record, NOW, "Synthetic revocation")
        history.append({"schema_version": "1.0", "sequence": 2, "events": [revoke]})
        if mutation == "unknown_record":
            revoke["approval_id"] = str(uuid4())
        elif mutation == "record_on_revoke":
            revoke["record"] = record
        elif mutation == "old_time":
            revoke["at"] = timestamp(NOW - timedelta(seconds=1))
        elif mutation == "future_time":
            # Structurally possible timestamps are also checked against the verifier's clock.
            revoke["at"] = timestamp(NOW + timedelta(days=1))
            with store.session(write=True) as (fd, txs, _, _):
                store.append(fd, txs, [revoke])
            with pytest.raises(InputError):
                assess(snapshot, store, clock=lambda: NOW)
            return
        elif mutation == "double_revoke":
            repeated = copy.deepcopy(revoke)
            repeated["event_id"] = str(uuid4())
            history[-1]["events"].append(repeated)
        elif mutation == "missing_successor":
            revoke["type"] = "REPLACED"
            revoke["replacement_id"] = str(uuid4())
    with pytest.raises(InputError):
        replay(history)


@pytest.mark.parametrize(
    "replacement",
    [
        "    steps: invalid\n",
        "    steps: [invalid]\n",
        "    steps: [{uses: actions/checkout@v4, run: echo demo}]\n",
        "    steps: [{run: 42}]\n",
        "    steps: [{uses: actions/checkout@v4, with: invalid}]\n",
        "    steps: [{run: echo demo, unexpected: true}]\n",
        "    defaults: invalid\n    steps: [{run: echo demo}]\n",
    ],
)
def test_unsupported_execution_shapes(tmp_path, replacement):
    content = WORKFLOW[: WORKFLOW.index("    steps:")] + replacement
    root, _ = make_repo(tmp_path, content)
    result = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    assert result["analysis_status"] == "incomplete"


def test_reusable_and_oidc_context(tmp_path):
    content = "on: push\npermissions: {id-token: write}\njobs:\n  release:\n    uses: example/shared/.github/workflows/release.yml@v1\n    secrets: inherit\n"
    root, file = make_repo(tmp_path, content)
    snapshot = security_snapshot(str(root), "demo/project", clock=lambda: NOW)
    context = snapshot["contexts"][0]
    assert context["authentication"]["oidc_requested"]
    assert context["authentication"]["secret_reference"]
    file.write_text(content.replace("@v1", "@v2"))
    changed = security_snapshot(str(root), "demo/project", clock=lambda: NOW)[
        "contexts"
    ][0]
    assert context["components"]["reusable"] != changed["components"]["reusable"]


def test_new_approval_requires_target_boundary_and_nonfuture_snapshot(tmp_path):
    root, _, store, snapshot, old = setup_approval(tmp_path)
    options = dict(
        target=str(root),
        store=store,
        workflow=old["workflow"],
        job_id="release",
        reviewer="Test",
        reason="Synthetic review",
        expires_in="1d",
        replace=old["approval_id"],
        clock=lambda: NOW,
    )
    future = copy.deepcopy(snapshot)
    future["created_at"] = timestamp(NOW + timedelta(seconds=1))
    with pytest.raises(InputError):
        approve(future, **options)
    store.targets = []
    with pytest.raises(InputError):
        approve(snapshot, **options)


def test_revoked_predecessor_requires_explicit_replacement(tmp_path):
    from hubgrard.approvals.approval_manager import revoke

    _, _, store, _, record = setup_approval(tmp_path)
    revoke(store, record["approval_id"], "Synthetic revocation", clock=lambda: NOW)
    new = copy.deepcopy(record)
    new["approval_id"] = str(uuid4())
    with store.session(write=True) as (fd, transactions, _, _):
        with pytest.raises(InputError):
            store.append(
                fd,
                transactions,
                [
                    event(
                        "CREATED",
                        new,
                        NOW,
                        "Unlinked synthetic successor",
                        include_record=True,
                    )
                ],
            )
