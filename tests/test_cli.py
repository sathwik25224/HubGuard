import hashlib
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from privguard.cli import main, render_json, render_text, scan


@pytest.mark.parametrize("fixture,status,code", [
    ("broad", "complete", 0), ("restricted", "complete", 0),
    ("inherited", "complete", 0), ("invalid", "incomplete", 2),
])
def test_cli_status_and_exit(fixture_root, capsys, fixture, status, code):
    assert main(["scan", str(fixture_root / fixture), "--format", "json"]) == code
    output = capsys.readouterr()
    assert json.loads(output.out)["scan_status"] == status
    assert output.err == ""


def test_no_workflows_is_distinct(tmp_path, capsys):
    assert main(["scan", str(tmp_path), "--format", "json"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["scan_status"] == "no_workflows"
    assert report["jobs"] == []
    assert report["diagnostics"] == []


def test_empty_directory_text(tmp_path, capsys):
    main(["scan", str(tmp_path)])
    assert "not a clean scan" in capsys.readouterr().out


def test_installed_command_and_module(fixture_root):
    root = str(fixture_root / "broad")
    executable = Path(sys.executable).parent / "privguard"
    command = subprocess.run([str(executable), "scan", root, "--format", "json"], capture_output=True, text=True, check=True)
    module = subprocess.run([sys.executable, "-m", "privguard", "scan", root, "--format", "json"], capture_output=True, text=True, check=True)
    assert command.stdout == module.stdout
    assert command.stderr == module.stderr == ""
    assert json.loads(command.stdout)["summary"] == {"diagnostics": 0, "findings": 1, "jobs": 2}


def test_stable_json_across_working_directories(fixture_root, tmp_path, monkeypatch):
    target = fixture_root / "broad"
    first = render_json(scan(str(target)))
    monkeypatch.chdir(tmp_path)
    second = render_json(scan(str(target)))
    assert first == second
    result = json.loads(first)
    assert result["schema_version"] == "1.0"
    assert str(target) not in first
    assert result["jobs"][0]["findings"] == []
    assert first.endswith("\n")


def test_partial_scan_retains_good_file(workflow):
    root = workflow("on: push\npermissions: {}\njobs: {build: {}}", name="good.yaml")
    workflow("on: [broken", name="bad.yml")
    report = scan(str(root))
    assert report.scan_status == "incomplete"
    assert report.files_discovered == report.files_attempted == 2
    assert report.files_parsed == 1
    assert report.jobs[0].file == ".github/workflows/good.yaml"


def test_target_is_read_only_and_cannot_execute_or_connect(workflow, monkeypatch):
    root = workflow("on: push\npermissions: {}\njobs:\n  build:\n    env: {TOKEN: ENV_SENTINEL}\n    steps:\n      - run: RUN_SENTINEL\n")
    (root / "sitecustomize.py").write_text("raise RuntimeError('target imported')")
    (root / "privguard.py").write_text("raise RuntimeError('target imported')")
    files = sorted(path for path in root.rglob("*") if path.is_file())
    before = {str(path): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns) for path in files}
    def forbidden(*args, **kwargs):
        pytest.fail("Scanning must not spawn processes or connect to a network")
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    monkeypatch.setattr(socket, "socket", forbidden)
    report = scan(str(root))
    output = render_json(report) + render_text(report)
    assert "ENV_SENTINEL" not in output and "RUN_SENTINEL" not in output
    after = {str(path): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns) for path in files}
    assert before == after
    assert sorted(path for path in root.rglob("*") if path.is_file()) == files


@pytest.mark.parametrize("content", [
    "on: [SECRET_SENTINEL",
    "on: push\npermissions: !SECRET_SENTINEL x\njobs: {build: {}}",
    "on: push\npermissions: {contents: SECRET_SENTINEL}\njobs: {build: {}}",
    'on: push\npermissions: {"/sensitive/SECRET_SENTINEL": write}\njobs: {build: {}}',
    'on: "\\e[31mSECRET_SENTINEL"\njobs: {build: {}}',
    "on: push\nx: &a SECRET_SENTINEL\ny: &a SECRET_SENTINEL\njobs: {build: {}}",
])
def test_malformed_content_is_never_echoed(workflow, capsys, content):
    root = workflow(content)
    assert main(["scan", str(root), "--format", "json"]) == 2
    output = capsys.readouterr()
    assert "SECRET_SENTINEL" not in output.out + output.err
    assert "Traceback" not in output.out + output.err
    assert "\x1b" not in output.out + output.err
    assert str(root) not in output.out + output.err


def test_terminal_controls_in_filenames_are_escaped(workflow):
    root = workflow(name="bad\x1b[31m\n\u202e.yml")
    report = scan(str(root))
    for output in (render_json(report), render_text(report)):
        assert "\x1b" not in output and "\u202e" not in output
        assert "\\u001b" in output and "\\u202e" in output
        assert "bad\n" not in output


def test_argparse_never_echoes_bad_argument(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["scan", "unused", "--format", "\x1b[31m/sensitive/path"])
    assert caught.value.code == 2
    output = capsys.readouterr()
    assert "\x1b" not in output.err and "/sensitive/path" not in output.err


def test_finding_is_self_contained(fixture_root):
    finding = json.loads(render_json(scan(str(fixture_root / "broad"))))["jobs"][1]["findings"][0]
    assert set(finding) == {"file", "job_id", "triggers", "scope", "declared_level", "source_location", "permission_source", "rule_id", "severity", "category", "reason", "limitations"}
    assert finding["source_location"] == {"line": 3, "column": 1}


def test_file_count_limit_marks_scan_incomplete(workflow):
    for index in range(101):
        root = workflow("on: push\npermissions: {}\njobs: {build: {}}", name=f"{index:03}.yml")
    report = scan(str(root))
    assert report.scan_status == "incomplete"
    assert report.files_skipped == 1
    assert len(report.jobs) == 100


def test_invalid_target_has_no_absolute_path(tmp_path, capsys):
    assert main(["scan", str(tmp_path / "missing"), "--format", "json"]) == 2
    output = capsys.readouterr()
    assert str(tmp_path) not in output.out
    assert json.loads(output.out)["scan_status"] == "incomplete"


def test_report_job_budget_is_scan_wide(workflow):
    content = "on: push\njobs: {" + ",".join(f"j{i:04}: {{}}" for i in range(600)) + "}"
    root = workflow(content, name="a.yml")
    workflow(content, name="b.yml")
    report = scan(str(root))
    assert report.scan_status == "incomplete"
    assert len(report.jobs) == 1_000
    assert report.diagnostics[-1].code == "report_limit"


def test_report_permission_budget_bounds_inheritance(workflow):
    scopes = ",".join(f"future-{i}: read" for i in range(100))
    jobs = ",".join(f"j{i:04}: {{}}" for i in range(200))
    root = workflow(f"on: push\npermissions: {{{scopes}}}\njobs: {{{jobs}}}")
    report = scan(str(root))
    rows = sum(len(w.workflow_permissions.declarations) for w in report.workflows)
    rows += sum(len(j.job_permissions.declarations) + len(j.permissions) for j in report.jobs)
    assert rows <= 20_000
    assert len(report.jobs) < 200
    assert report.scan_status == "incomplete"
    assert any(d.code == "report_limit" for d in report.diagnostics)


def test_text_diagnostics_identify_scope_job_and_line(workflow):
    root = workflow("on: push\njobs:\n  build:\n    permissions:\n      id-token: read\n")
    output = render_text(scan(str(root)))
    assert 'job="build", scope="id-token", line=5' in output


def test_report_and_cli_share_scanner_version(fixture_root):
    from privguard import __version__
    assert scan(str(fixture_root / "broad")).scanner_version == __version__
