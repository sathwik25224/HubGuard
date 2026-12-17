import hashlib
import json
import os
import socket
import subprocess

import pytest

from hubgrard.cli import main
from hubgrard.reporting.advice_report import advise
from hubgrard.reporting.explanation_formatter import (
    render_advice_json,
    render_advice_text,
)


@pytest.mark.parametrize(
    "fixture",
    [
        "checkout_only",
        "python_testing",
        "release_workflow",
        "unknown_action",
        "mixed_permissions",
        "malicious_input",
    ],
)
def test_cli_fixtures(fixture_root, capsys, fixture):
    assert (
        main(
            [
                "advise",
                str(fixture_root / fixture),
                "--no-ai",
                "--patch-preview",
                "--format",
                "json",
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["schema_version"] == "2.0" and result["analysis_status"] == "complete"


def test_sibling_override(fixture_root):
    result = advise(
        str(fixture_root / "mixed_permissions"), no_ai=True, patch_preview=True
    )
    jobs = {j["job_id"]: j for j in result["jobs"]}
    assert jobs["checkout"]["patch_available"]
    assert jobs["restricted"]["recommendation"]["status"] == "NO_CHANGE_RECOMMENDED"
    assert not jobs["inherited"]["patch_available"]


def test_stable_json_and_no_execution(fixture_root, monkeypatch):
    target = fixture_root / "checkout_only"
    path = target / ".github/workflows/ci.yml"
    before = (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)

    def forbidden(*a, **k):
        pytest.fail("No execution or network allowed")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    a = render_advice_json(advise(str(target), no_ai=True, patch_preview=True))
    b = render_advice_json(advise(str(target), no_ai=True, patch_preview=True))
    assert a == b and str(target) not in a
    assert before == (
        hashlib.sha256(path.read_bytes()).hexdigest(),
        path.stat().st_mtime_ns,
    )


@pytest.mark.parametrize(
    "fixture,status", [("invalid", "incomplete"), ("inherited", "complete")]
)
def test_input_status(fixture_root, capsys, fixture, status):
    code = main(["advise", str(fixture_root / fixture), "--no-ai", "--format", "json"])
    assert code == (0 if status == "complete" else 2)
    assert json.loads(capsys.readouterr().out)["analysis_status"] == status


def test_no_workflows(tmp_path, capsys):
    assert main(["advise", str(tmp_path), "--no-ai"]) == 2
    assert "not a clean analysis" in capsys.readouterr().out


def test_controls_and_sensitive_context(workflow):
    target = workflow(
        "on: push\npermissions: write-all\njobs:\n  build:\n    steps:\n      - uses: actions/checkout@v4\n",
        name="bad\x1b[31m\u202e.yml",
    )
    report = advise(str(target), no_ai=True, patch_preview=True)
    for output in (render_advice_json(report), render_advice_text(report)):
        assert "\x1b" not in output and "\u202e" not in output


def test_step_budget(workflow):
    target = workflow(
        "on: push\njobs:\n  build:\n    steps:\n"
        + "      - uses: actions/checkout@v4\n" * 101
    )
    result = advise(str(target), no_ai=True)
    assert (
        result["analysis_status"] == "incomplete"
        and result["diagnostics"][-1]["code"] == "advice_limit"
    )


@pytest.mark.parametrize(
    "content",
    [
        "on: push\non: push\njobs: {build: {}}",
        "on: push\npermissions: {id-token: read}\njobs: {build: {}}",
        "on: push\npermissions: {future-scope: write}\njobs: {build: {}}",
        "on: push\nx: &x 1\ny: *x\njobs: {build: {}}",
    ],
)
def test_invalid_input_fails_closed(workflow, content):
    result = advise(str(workflow(content)), no_ai=True, patch_preview=True)
    assert result["analysis_status"] == "incomplete"
    assert not any(j["patch_available"] for j in result["jobs"])


def test_symlink_advice_refused(workflow, tmp_path):
    root = workflow()
    link = tmp_path / "linked"
    link.symlink_to(root, target_is_directory=True)
    assert advise(str(link), no_ai=True)["analysis_status"] == "incomplete"


def test_scan_output_compatible_with_baseline(fixture_root):
    # The report schema and rule decisions remain the Day 1 contract.
    from hubgrard.cli import scan

    result = scan(str(fixture_root / "broad")).to_dict()
    assert result["schema_version"] == "1.0"
    assert result["summary"] == {"jobs": 2, "findings": 1, "diagnostics": 0}
    assert [f["rule_id"] for j in result["jobs"] for f in j["findings"]] == ["PG001"]


def test_ai_job_budget(fixture_root, workflow, monkeypatch):
    from hubgrard.ai.ollama_client import OllamaClient

    calls = []
    monkeypatch.setattr(OllamaClient, "available", lambda self: True)
    monkeypatch.setattr(
        OllamaClient,
        "explain",
        lambda *args: calls.append(1) or '{"explanation_ids":["runtime_unknown"]}',
    )
    text = "on: push\npermissions: write-all\njobs:\n"
    for i in range(6):
        text += f"  job{i}:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
    result = advise(str(workflow(text)), explain=True)
    assert len(calls) == 4
    assert result["jobs"][-1]["ai_status"] == "fallback_request_budget"
    assert result["analysis_status"] == "complete"


def test_report_evidence_budget(workflow, monkeypatch):
    monkeypatch.setattr("hubgrard.reporting.advice_report.MAX_EVIDENCE", 1)
    root = workflow(
        "on: push\njobs:\n  a:\n    steps:\n      - uses: actions/checkout@v4\n  b:\n    steps:\n      - uses: actions/checkout@v4\n"
    )
    result = advise(str(root), no_ai=True)
    assert result["analysis_status"] == "incomplete" and len(result["jobs"]) == 1


def test_ai_status_without_server(monkeypatch, capsys):
    from hubgrard.ai.ollama_client import AIUnavailable, OllamaClient

    def fail(self):
        raise AIUnavailable("provider_unavailable")

    monkeypatch.setattr(OllamaClient, "available", fail)
    assert main(["ai", "status"]) == 2
    assert "offline fallback" in capsys.readouterr().out


def test_combined_cli_with_mock_ai(fixture_root, monkeypatch, capsys):
    from hubgrard.ai.ollama_client import OllamaClient

    monkeypatch.setattr(OllamaClient, "available", lambda self: True)
    monkeypatch.setattr(
        OllamaClient, "explain", lambda *args: '{"explanation_ids":["validate"]}'
    )
    assert (
        main(
            [
                "advise",
                str(fixture_root / "checkout_only"),
                "--explain",
                "local",
                "--patch-preview",
            ]
        )
        == 0
    )
    text = capsys.readouterr().out
    assert "Local AI advisory:" in text and "+    permissions:" in text


def test_late_incomplete_analysis_withholds_earlier_previews(workflow):
    content = (
        "on: push\npermissions: write-all\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n  z:\n    runs-on: ubuntu-latest\n    steps:\n"
        + "      - uses: actions/checkout@v4\n" * 101
    )
    result = advise(str(workflow(content)), no_ai=True, patch_preview=True)
    assert result["analysis_status"] == "incomplete"
    assert result["jobs"][0]["patch_preview"] is None
    assert result["summary"]["patch_previews"] == 0
