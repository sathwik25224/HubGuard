import json
from hashlib import sha256

import pytest

from hubgrard.cli import main

COMMIT = "a" * 40
AS_OF = "2026-12-31T12:00:00Z"
WORKFLOW = """on: [push, release]
jobs:
  publish:
    permissions: {contents: write, packages: write}
    runs-on: ubuntu-latest
    steps:
      - run: echo synthetic
"""


def record(run_id="1", level="read", trigger="push", **changes):
    value = {
        "source": {"type": "native", "version": "1.0"},
        "provenance_status": "unverified",
        "repository_id": "demo/project",
        "commit_id": COMMIT,
        "workflow": ".github/workflows/ci.yml",
        "job_id": "publish",
        "context_fingerprint": None,
        "run_id": run_id,
        "attempt": 1,
        "matrix": {},
        "trigger": trigger,
        "completed_at": "2026-12-30T12:00:00Z",
        "outcome": "success",
        "coverage": "complete",
        "evidence_kind": "measured_operation",
        "scopes": {"contents": level},
    }
    return value | changes


def inputs(tmp_path, records, text=WORKFLOW):
    target = tmp_path / "target"
    workflow = target / ".github/workflows/ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(text)
    imported = tmp_path / "observations.json"
    imported.write_text(json.dumps({"schema_version": "1.0", "records": records}))
    trust = tmp_path / "trust.json"
    trust.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "imports": [
                    {
                        "sha256": sha256(imported.read_bytes()).hexdigest(),
                        "status": "simulated",
                    }
                ],
            }
        )
    )
    return target, imported, trust


def run_usage(target, imported, trust=None):
    from hubgrard.observations.aggregate import usage

    return usage(
        str(target),
        repository_id="demo/project",
        commit=COMMIT,
        imports=[str(imported)] if imported else [],
        trust_path=str(trust) if trust else None,
        as_of=AS_OF,
    )


def scope(report, name="contents", index=0):
    return next(row for row in report["jobs"][index]["scopes"] if row["scope"] == name)


def test_highest_observation_survives_skipped_run(tmp_path):
    target, imported, trust = inputs(
        tmp_path,
        [
            record(),
            record("2"),
            record("3", "write", "release"),
            record("4", outcome="skipped", coverage="skipped", scopes={}),
        ],
    )
    report = run_usage(target, imported, trust)
    assert report["exit_code"] == 0
    assert scope(report)["observed_level"] == "write"
    assert scope(report)["state"] == "observed_write"
    assert report["jobs"][0]["coverage"]["skipped_jobs"] == 1
    assert report["jobs"][0]["coverage"]["distinct_runs"] == 4
    assert scope(report, "packages")["state"] == "no_data"


def test_removing_release_warns_about_missing_scenario(tmp_path):
    target, imported, trust = inputs(tmp_path, [record(), record("2")])
    report = run_usage(target, imported, trust)
    assert scope(report)["observed_level"] == "read"
    assert report["jobs"][0]["coverage"]["missing_triggers"] == ["release"]
    assert "missing_trigger_coverage" in report["jobs"][0]["coverage"]["warnings"]


def test_self_asserted_trust_is_quarantined(tmp_path):
    target, imported, _ = inputs(tmp_path, [record(provenance_status="verified")])
    report = run_usage(target, imported)
    assert report["exit_code"] == 2
    assert report["summary"]["accepted"] == 0
    assert report["quarantined"][0]["reason"] == "unverified_provenance"
    assert scope(report)["state"] == "no_data"


def test_trust_is_bound_to_exact_bytes(tmp_path):
    target, imported, trust = inputs(tmp_path, [record()])
    imported.write_text(imported.read_text() + "\n")
    report = run_usage(target, imported, trust)
    assert report["quarantined"][0]["reason"] == "unverified_provenance"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"repository_id": "other/project"}, "wrong_repository"),
        ({"commit_id": "b" * 40}, "stale_commit"),
        ({"workflow": ".github/workflows/other.yml"}, "unknown_job"),
        ({"job_id": "other"}, "unknown_job"),
        ({"matrix": {"os": "linux"}}, "matrix_mismatch"),
        ({"trigger": "workflow_dispatch"}, "trigger_mismatch"),
        ({"context_fingerprint": "b" * 64}, "context_conflict"),
        ({"completed_at": "2025-12-30T12:00:00Z"}, "stale_evidence"),
        ({"completed_at": "2027-12-30T12:00:00Z"}, "future_evidence"),
    ],
)
def test_quarantine_reasons(tmp_path, change, reason):
    target, imported, trust = inputs(tmp_path, [record(**change)])
    report = run_usage(target, imported, trust)
    assert report["exit_code"] == 2
    assert report["summary"]["quarantined"] == 1
    assert report["quarantined"][0]["reason"] == reason
    assert not report["jobs"][0]["observations"]


@pytest.mark.parametrize(
    "change",
    [
        {"scopes": {"contents": "admin"}},
        {"scopes": {"id-token": "read"}},
        {"scopes": {"invented": "write"}},
        {"outcome": "unknown"},
        {"attempt": 0},
        {"attempt": True},
        {"coverage": "skipped"},
        {"outcome": "skipped", "coverage": "skipped"},
        {"coverage": "none"},
        {"completed_at": "2026-02-30T12:00:00Z"},
        {"source": {"type": "monitor", "version": "v1"}},
        {"headers": {"Authorization": "SECRET_SENTINEL"}},
        {"environment": {"PASSWORD": "SECRET_SENTINEL"}},
        {"matrix": {"os": "\x1b[31mHOSTILE"}},
        {"job_id": "<script>SECRET_SENTINEL</script>"},
        {"run_id": "SECRET_SENTINEL"},
        {"run_id": "1\n"},
        {"matrix": {"os": "linux\n"}},
        {"labels": ["SECRET_SENTINEL"]},
        {"extra": "SECRET_SENTINEL" * 1000},
    ],
)
def test_malformed_records_are_counted_without_echo(tmp_path, change):
    target, imported, trust = inputs(tmp_path, [record(**change), record("2")])
    report = run_usage(target, imported, trust)
    assert report["exit_code"] == 2
    assert report["summary"]["rejected"] == 1
    assert report["summary"]["accepted"] == 1
    assert "SECRET_SENTINEL" not in json.dumps(report)
    assert "HOSTILE" not in json.dumps(report)


@pytest.mark.parametrize("bad", [None, [], "SECRET_SENTINEL", 5, {}])
def test_nonrecords_are_rejected(tmp_path, bad):
    target, imported, trust = inputs(tmp_path, [bad])
    report = run_usage(target, imported, trust)
    assert report["summary"]["rejected"] == 1
    assert report["exit_code"] == 2


def test_deduplication_and_attempts(tmp_path):
    target, imported, trust = inputs(
        tmp_path, [record(), record(), record(attempt=2, scopes={"contents": "write"})]
    )
    report = run_usage(target, imported, trust)
    assert report["summary"]["accepted"] == 2
    assert report["summary"]["deduplicated"] == 1
    assert report["jobs"][0]["coverage"]["distinct_runs"] == 1
    assert report["jobs"][0]["coverage"]["distinct_attempts"] == 2
    assert scope(report)["observed_level"] == "write"


def test_conflicting_duplicates_are_not_silently_chosen(tmp_path):
    target, imported, trust = inputs(tmp_path, [record(), record(level="write")])
    report = run_usage(target, imported, trust)
    assert report["summary"]["accepted"] == 0
    assert report["summary"]["quarantined"] == 2
    assert scope(report)["state"] == "inconsistent_evidence"
    assert scope(report)["observed_level"] is None
    assert {r["reason"] for r in report["quarantined"]} == {"conflicting_duplicate"}


def test_duplicate_import_file(tmp_path):
    from hubgrard.observations.aggregate import usage

    target, imported, trust = inputs(tmp_path, [record()])
    report = usage(
        str(target),
        repository_id="demo/project",
        commit=COMMIT,
        imports=[str(imported)] * 2,
        trust_path=str(trust),
        as_of=AS_OF,
    )
    assert report["summary"]["deduplicated"] == 1
    assert report["summary"]["accepted"] == 1


def test_recommendations_are_not_measurements(tmp_path):
    target, imported, trust = inputs(
        tmp_path,
        [
            record(
                level="write",
                evidence_kind="reported_recommendation",
                coverage="partial",
            )
        ],
    )
    report = run_usage(target, imported, trust)
    assert scope(report)["state"] == "no_data"
    assert scope(report)["observed_level"] is None
    assert scope(report)["reported_recommendation"] == "write"
    assert report["jobs"][0]["coverage"]["covered_triggers"] == []


@pytest.mark.parametrize(
    ("level", "coverage", "outcome", "state"),
    [
        ("none", "complete", "success", "no_use_observed"),
        ("none", "partial", "success", "no_data"),
        ("none", "complete", "failure", "no_data"),
        ("write", "partial", "failure", "observed_write"),
    ],
)
def test_nonuse_requires_successful_complete_measurement(
    tmp_path, level, coverage, outcome, state
):
    target, imported, trust = inputs(
        tmp_path, [record(level=level, coverage=coverage, outcome=outcome)]
    )
    assert scope(run_usage(target, imported, trust))["state"] == state


def test_missing_observations_is_not_nonuse(tmp_path):
    target, _, _ = inputs(tmp_path, [])
    report = run_usage(target, None)
    assert report["exit_code"] == 0
    assert scope(report)["state"] == "no_data"
    assert scope(report)["coverage"] == "incomplete"


def test_exceeding_declaration_requests_investigation(tmp_path):
    target, imported, trust = inputs(
        tmp_path,
        [record(level="write")],
        text=WORKFLOW.replace("contents: write", "contents: read"),
    )
    row = scope(run_usage(target, imported, trust))
    assert row["state"] == "inconsistent_evidence"
    assert row["exceeds_declaration"] is True
    assert row["observed_level"] == "write"
    assert any(
        "not evidence of compromise" in s for s in row["suggested_manual_verification"]
    )


def test_matrix_coverage_crosses_triggers_and_variants(tmp_path):
    text = WORKFLOW.replace(
        "    runs-on:",
        "    strategy:\n      matrix:\n        os: [linux, windows]\n    runs-on:",
    )
    target, imported, trust = inputs(
        tmp_path,
        [
            record(matrix={"os": "linux"}),
            record("2", matrix={"os": "windows"}, trigger="release"),
        ],
        text=text,
    )
    report = run_usage(target, imported, trust)
    cov = report["jobs"][0]["coverage"]
    assert cov["missing_triggers"] == []
    assert cov["missing_matrix_variants"] == []
    assert len(cov["missing_scenarios"]) == 2
    assert scope(report)["coverage"] == "incomplete"
    # Labels are used to match, but only opaque variant identities leave the importer.
    assert '"linux"' not in json.dumps(report)


def test_missing_matrix_variant(tmp_path):
    text = WORKFLOW.replace(
        "    runs-on:",
        "    strategy:\n      matrix:\n        os: [linux, windows]\n    runs-on:",
    )
    target, imported, trust = inputs(
        tmp_path, [record(matrix={"os": "linux"})], text=text
    )
    assert (
        len(
            run_usage(target, imported, trust)["jobs"][0]["coverage"][
                "missing_matrix_variants"
            ]
        )
        == 1
    )


@pytest.mark.parametrize(
    "strategy",
    [
        "[bad]",
        "{matrix: '${{ fromJSON(needs.setup.outputs.matrix) }}'}",
        "{matrix: {os: []}}",
        "{matrix: []}",
    ],
)
def test_unresolved_matrix_fails_closed(tmp_path, strategy):
    text = WORKFLOW.replace("    runs-on:", f"    strategy: {strategy}\n    runs-on:")
    target, imported, trust = inputs(tmp_path, [record()], text=text)
    report = run_usage(target, imported, trust)
    assert report["exit_code"] == 2
    assert report["jobs"][0]["coverage"]["expected_matrix_variants"] is None
    assert report["quarantined"][0]["reason"] == "unresolved_matrix"


def test_static_include_exclude_and_type_sensitive_matrix(tmp_path):
    text = WORKFLOW.replace(
        "    runs-on:",
        "    strategy:\n      matrix:\n        version: [1, 2]\n        exclude: [{version: 2}]\n        include: [{version: 1, os: linux}, {version: 3, os: windows}]\n    runs-on:",
    )
    target, imported, trust = inputs(
        tmp_path,
        [
            record(matrix={"version": 1, "os": "linux"}),
            record("2", matrix={"version": True, "os": "linux"}),
        ],
        text=text,
    )
    report = run_usage(target, imported, trust)
    assert report["summary"]["accepted"] == 1
    assert report["quarantined"][0]["reason"] == "matrix_mismatch"
    assert len(report["jobs"][0]["coverage"]["expected_matrix_variants"]) == 2


def test_correct_fingerprint_is_accepted(tmp_path):
    from hubgrard.comparison.snapshot import build_snapshot

    target, imported, trust = inputs(tmp_path, [record()])
    fingerprint = build_snapshot(
        str(target), repository_id="demo/project"
    ).security_contexts[0]["context_fingerprint"]
    assert fingerprint
    data = json.loads(imported.read_text())
    data["records"][0]["context_fingerprint"] = fingerprint
    imported.write_text(json.dumps(data))
    trust.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "imports": [
                    {
                        "sha256": sha256(imported.read_bytes()).hexdigest(),
                        "status": "verified",
                    }
                ],
            }
        )
    )
    report = run_usage(target, imported, trust)
    assert report["summary"]["accepted"] == 1
    assert report["jobs"][0]["coverage"]["provenance"] == ["verified"]
    assert "context_unbound" not in report["jobs"][0]["coverage"]["warnings"]


def cli_args(target, imported, trust=None):
    args = [
        "usage",
        str(target),
        "--repo-id",
        "demo/project",
        "--commit",
        COMMIT,
        "--import",
        str(imported),
        "--as-of",
        AS_OF,
    ]
    return args + (["--trust", str(trust)] if trust else [])


def test_cli_json_table_and_html(tmp_path, capsys):
    target, imported, trust = inputs(tmp_path, [record()])
    args = cli_args(target, imported, trust)
    assert main(args + ["--format", "json"]) == 0
    first = capsys.readouterr().out
    assert main(args + ["--format", "json"]) == 0
    assert capsys.readouterr().out == first
    assert main(args) == 0
    assert "Scope | Declared | Observed | Coverage" in capsys.readouterr().out
    assert main(args + ["--format", "html"]) == 0
    html = capsys.readouterr().out
    assert "connect-src 'none'" in html and "<script" not in html
    assert "simulated" in html


@pytest.mark.parametrize(
    "raw",
    [
        b'{"schema_version":"1.0","schema_version":"1.0","records":[]}',
        b'{"schema_version":"1.0","records":[{"attempt":1,"attempt":2}]}',
        b"{",
        b"NaN",
        b"\xff",
        b'{"schema_version":"9.0","records":[]}',
        b"[" * 20,
        b" " * 262145,
    ],
)
def test_invalid_import_has_no_traceback_or_payload(tmp_path, capsys, raw):
    target, imported, _ = inputs(tmp_path, [])
    imported.write_bytes(raw)
    assert main(cli_args(target, imported)) == 2
    output = capsys.readouterr()
    assert "Traceback" not in output.err
    assert not output.out


def test_symlinks_nonregular_and_unsafe_trust(tmp_path):
    from hubgrard.models import InputError

    target, imported, trust = inputs(tmp_path, [record()])
    linked = tmp_path / "linked.json"
    linked.symlink_to(imported)
    with pytest.raises(InputError):
        run_usage(target, linked, trust)
    nested = tmp_path / "nested"
    nested.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(InputError):
        run_usage(target, nested / imported.name, trust)
    unsafe = target / "trust.json"
    unsafe.write_bytes(trust.read_bytes())
    with pytest.raises(InputError, match="outside"):
        run_usage(target, imported, unsafe)
    with pytest.raises(InputError):
        run_usage(target, tmp_path, trust)


def test_reports_never_replace_or_write_target(tmp_path, capsys):
    target, imported, trust = inputs(tmp_path, [record()])
    args = cli_args(target, imported, trust)
    assert main(args + ["--output", str(target / "usage.json")]) == 2
    assert not (target / "usage.json").exists()
    output = tmp_path / "usage.json"
    output.write_text("preserve")
    assert main(args + ["--output", str(output)]) == 2
    assert output.read_text() == "preserve"
    assert "Traceback" not in capsys.readouterr().err


def test_original_scan_and_policy_identical_no_network_target_unchanged(
    tmp_path, monkeypatch
):
    import socket

    from hubgrard.cli import scan
    from hubgrard.reporting.comparison_report import review

    target, imported, trust = inputs(tmp_path, [record()])

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected socket access")

    monkeypatch.setattr(socket, "socket", forbidden)
    before = {
        p: (p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_mode)
        for p in target.rglob("*")
        if p.is_file()
    }
    original_scan = scan(str(target)).to_dict()
    original_policy = review(str(target), str(target))
    run_usage(target, imported, trust)
    assert scan(str(target)).to_dict() == original_scan
    assert review(str(target), str(target)) == original_policy
    assert before == {
        p: (p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_mode)
        for p in target.rglob("*")
        if p.is_file()
    }


def test_incomplete_scan_and_no_workflows_do_not_pass(tmp_path):
    target, imported, trust = inputs(tmp_path, [], text="on: [\n")
    assert run_usage(target, imported, trust)["exit_code"] == 2
    (target / ".github/workflows/ci.yml").unlink()
    report = run_usage(target, imported, trust)
    assert report["exit_code"] == 2
    assert report["scan"]["source_status"] == "no_workflows"


def test_conflicting_run_trigger_across_attempts(tmp_path):
    target, imported, trust = inputs(
        tmp_path, [record(), record(attempt=2, trigger="release")]
    )
    report = run_usage(target, imported, trust)
    assert report["exit_code"] == 2
    assert report["summary"]["accepted"] == 0
    assert {r["reason"] for r in report["quarantined"]} == {"conflicting_run_metadata"}


def test_import_record_and_scenario_limits(tmp_path):
    from hubgrard.models import InputError
    from hubgrard.observations.aggregate import usage

    target, imported, trust = inputs(tmp_path, [])
    with pytest.raises(InputError, match="eight"):
        usage(
            str(target),
            repository_id="demo/project",
            commit=COMMIT,
            imports=[str(imported)] * 9,
        )
    imported.write_text(json.dumps({"schema_version": "1.0", "records": [{}] * 1001}))
    with pytest.raises(InputError, match="1,000"):
        run_usage(target, imported)
    workflow = target / ".github/workflows/ci.yml"
    workflow.write_text(
        WORKFLOW.replace(
            "    runs-on:",
            "    strategy:\n      matrix:\n        a: [1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17]\n        b: [1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17]\n    runs-on:",
        )
    )
    report = run_usage(target, None)
    assert report["exit_code"] == 2
    assert "unresolved_matrix" in report["jobs"][0]["coverage"]["warnings"]


def test_fifo_and_linked_trust_refused(tmp_path):
    import os

    from hubgrard.models import InputError

    target, imported, trust = inputs(tmp_path, [])
    fifo = tmp_path / "pipe"
    os.mkfifo(fifo)
    with pytest.raises(InputError):
        run_usage(target, fifo)
    linked = tmp_path / "trust-link"
    os.link(trust, linked)
    with pytest.raises(InputError):
        run_usage(target, imported, linked)


def test_invalid_cli_identity_is_not_echoed(tmp_path, capsys):
    target, imported, _ = inputs(tmp_path, [])
    assert (
        main(cli_args(target, imported) + ["--repo-id", "\x1b[31mSECRET_SENTINEL"]) == 2
    )
    result = capsys.readouterr()
    assert "SECRET_SENTINEL" not in result.err and "\x1b" not in result.err
    assert "Traceback" not in result.err


def test_html_and_text_escape_hostile_target_filename(tmp_path):
    from hubgrard.reporting.usage import render

    target, _, _ = inputs(tmp_path, [])
    file = target / ".github/workflows/ci.yml"
    file.rename(file.parent / "<script>\x1b[31m.yml")
    report = run_usage(target, None)
    html = render(report, "html")
    text = render(report, "text")
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "\x1b" not in html and "\x1b" not in text
    assert str(tmp_path) not in json.dumps(report)


def test_sensitive_target_values_do_not_enter_report(tmp_path):
    from hubgrard.reporting.usage import render

    text = WORKFLOW.replace("echo synthetic", "echo SECRET_SCRIPT_SENTINEL").replace(
        "    runs-on:", "    env: {PRIVATE: SECRET_ENV_SENTINEL}\n    runs-on:"
    )
    target, imported, trust = inputs(tmp_path, [record()], text=text)
    report = run_usage(target, imported, trust)
    for format in ("json", "text", "html"):
        assert "SECRET_SCRIPT_SENTINEL" not in render(report, format)
        assert "SECRET_ENV_SENTINEL" not in render(report, format)


def test_missing_context_cannot_accept_claimed_fingerprint(tmp_path):
    text = WORKFLOW.replace("    steps:\n      - run: echo synthetic\n", "")
    target, imported, trust = inputs(
        tmp_path, [record(context_fingerprint="c" * 64)], text=text
    )
    report = run_usage(target, imported, trust)
    assert report["quarantined"][0]["reason"] == "context_conflict"


def test_unknown_default_and_empty_declaration(tmp_path):
    target, imported, trust = inputs(
        tmp_path,
        [record()],
        text=WORKFLOW.replace(
            "    permissions: {contents: write, packages: write}\n", ""
        ),
    )
    report = run_usage(target, imported, trust)
    assert scope(report)["declared_level"] == "unknown"
    assert not scope(report)["exceeds_declaration"]
    workflow = target / ".github/workflows/ci.yml"
    workflow.write_text(WORKFLOW.replace("{contents: write, packages: write}", "{}"))
    report = run_usage(target, imported, trust)
    assert scope(report)["declared_level"] == "none"
    assert scope(report)["exceeds_declaration"]
