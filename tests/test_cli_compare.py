import json

import pytest
from test_permission_diff import pair, yaml

from hubgrard.cli import main


@pytest.mark.parametrize(
    "after,expected",
    [
        ("{contents: read}", 0),
        ("{contents: write}", 1),
        ("write-all", 1),
        ("invalid", 2),
    ],
)
def test_exit_and_json(tmp_path, capsys, after, expected):
    pair(tmp_path, yaml("{contents: read}"), yaml(after))
    assert (
        main(
            [
                "compare",
                str(tmp_path / "base"),
                str(tmp_path / "head"),
                "--format",
                "json",
                "--ci",
            ]
        )
        == expected
    )
    capture = capsys.readouterr()
    data = json.loads(capture.out)
    assert data["analysis_status"] == ("incomplete" if expected == 2 else "complete")
    assert not capture.err


def test_bundle_despite_block_and_readonly_targets(tmp_path, capsys):
    pair(tmp_path, yaml("{contents: read}"), yaml("write-all"))
    before = {str(p): p.read_bytes() for p in tmp_path.rglob("*.yml")}
    args = [
        "compare",
        str(tmp_path / "base"),
        str(tmp_path / "head"),
        "--out",
        str(tmp_path / "reports"),
        "--ci",
    ]
    assert main(args) == 1
    assert {p.name for p in (tmp_path / "reports").iterdir()} == {
        "review.json",
        "review.html",
        "summary.txt",
    }
    assert (
        json.loads((tmp_path / "reports/review.json").read_text())["decision"]
        == "BLOCKED"
    )
    assert main(args) == 2
    assert "already exists" in capsys.readouterr().err
    assert before == {str(p): p.read_bytes() for p in tmp_path.rglob("*.yml")}


def test_no_ai_even_configured(tmp_path, monkeypatch, capsys):
    import socket

    monkeypatch.setenv("HUBGRARD_AI_ENABLED", "1")

    def fail(*args, **kwargs):
        raise AssertionError("unexpected network")

    monkeypatch.setattr(socket.socket, "connect", fail)
    pair(tmp_path, yaml("{contents: read}"), yaml("{contents: read}"))
    assert (
        main(["compare", str(tmp_path / "base"), str(tmp_path / "head"), "--ci"]) == 0
    )
    assert main(["check", str(tmp_path / "head"), "--format", "json"]) == 0
    capsys.readouterr()


def test_policy_help_validation_and_bad_combinations(tmp_path, capsys):
    assert main(["policy", "validate", "policies/strict.json"]) == 0
    assert main(["policy", "list"]) == 0
    for command in ("compare", "check", "policy"):
        with pytest.raises(SystemExit) as exc:
            main([command, "--help"])
        assert exc.value.code == 0
    with pytest.raises(SystemExit) as exc:
        main(["compare", "a", "b", "--out", "x", "--format", "json"])
    assert exc.value.code == 2
    assert main(["policy", "validate", str(tmp_path / "missing")]) == 2
    assert "Traceback" not in capsys.readouterr().err


@pytest.mark.parametrize("kind", ["symlink", "oversize", "duplicate", "invalid"])
def test_bad_workflows_fail_closed(tmp_path, capsys, kind):
    pair(tmp_path, yaml("{}"), yaml("{}"))
    path = tmp_path / "head/.github/workflows/ci.yml"
    if kind == "symlink":
        path.unlink()
        path.symlink_to(tmp_path / "base/.github/workflows/ci.yml")
    else:
        path.write_text(
            " " * 262145
            if kind == "oversize"
            else "on: push\non: push\njobs: {}"
            if kind == "duplicate"
            else "on: ["
        )
    assert (
        main(
            [
                "compare",
                str(tmp_path / "base"),
                str(tmp_path / "head"),
                "--format",
                "json",
            ]
        )
        == 2
    )
    report = json.loads(capsys.readouterr().out)
    assert report["decision"] == "INCOMPLETE"


def test_documented_scenarios(capsys):
    from pathlib import Path

    from hubgrard.policy.decisions import EXIT_CODES

    scenarios = Path(__file__).parent.parent / "examples/scenarios"
    expected = json.loads((scenarios / "expected.json").read_text())
    for name, decision in expected.items():
        root = scenarios / name
        code = main(
            [
                "compare",
                str(root / "base"),
                str(root / "head"),
                "--ci",
                "--format",
                "json",
            ]
        )
        assert code == EXIT_CODES[decision]
        assert json.loads(capsys.readouterr().out)["decision"] == decision


def test_html_output_and_json_determinism(tmp_path, capsys):
    pair(tmp_path, yaml("{contents: read}"), yaml("{contents: write}"))
    command = ["compare", str(tmp_path / "base"), str(tmp_path / "head"), "--ci"]
    assert (
        main(command + ["--format", "html", "--output", str(tmp_path / "report.html")])
        == 1
    )
    assert "<!doctype html>" in (tmp_path / "report.html").read_text()
    assert not capsys.readouterr().out
    main(command + ["--format", "json"])
    a = capsys.readouterr().out
    main(command + ["--format", "json"])
    b = capsys.readouterr().out
    assert a == b
