import json

from day4_helpers import WORKFLOW, make_repo

from hubgrard.cli import main
from hubgrard.demo import run_demo


def test_cli_lifecycle(tmp_path, capsys):
    root, file = make_repo(tmp_path)
    store, snapshot = str(tmp_path / "store"), str(tmp_path / "snapshot.json")
    assert main(["scan", str(root), "--format", "json"]) == 0
    assert main(["advise", str(root), "--no-ai"]) == 0
    assert (
        main(["snapshot", str(root), "--repo-id", "demo/project", "--out", snapshot])
        == 0
    )
    assert main(["snapshot-info", snapshot]) == 0
    args = [
        "approve",
        snapshot,
        "--target",
        str(root),
        "--workflow",
        ".github/workflows/release.yml",
        "--job",
        "release",
        "--reviewer",
        "Synthetic reviewer",
        "--reason",
        "Synthetic review",
        "--expires-in",
        "30d",
        "--approvals",
        store,
    ]
    capsys.readouterr()
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["operation"] == "preview"
    assert main(args + ["--confirm"]) == 0
    ident = json.loads(capsys.readouterr().out)["approval"]["approval_id"]
    verify = [
        "verify",
        str(root),
        "--repo-id",
        "demo/project",
        "--approvals",
        store,
        "--format",
        "json",
    ]
    assert main(verify) == 0
    file.write_text(WORKFLOW + "      - uses: example/tool@v1\n")
    assert main(verify) == 1
    assert (
        main(
            [
                "compare",
                str(root),
                str(root),
                "--repo-id",
                "demo/project",
                "--approvals",
                store,
                "--policy",
                "approval",
                "--out",
                str(tmp_path / "reports"),
                "--ci",
            ]
        )
        == 1
    )
    new_snapshot = str(tmp_path / "new.json")
    assert (
        main(
            ["snapshot", str(root), "--repo-id", "demo/project", "--out", new_snapshot]
        )
        == 0
    )
    args[1] = new_snapshot
    capsys.readouterr()
    assert main(args + ["--replace", ident, "--confirm"]) == 0
    new_id = json.loads(capsys.readouterr().out)["approval"]["approval_id"]
    assert main(verify) == 0
    assert (
        main(
            [
                "approvals",
                "revoke",
                new_id,
                "--reason",
                "Synthetic revoke",
                "--approvals",
                store,
            ]
        )
        == 0
    )
    assert main(verify) == 1
    for operation in [["list"], ["show", new_id], ["history"]]:
        assert main(["approvals", "--approvals", store] + operation) == 0
    assert main(["approvals", "show", "missing", "--approvals", store]) == 2
    assert main(["doctor", "--approvals", store]) == 0


def test_cli_errors_hide_paths_and_terminal_controls(tmp_path, capsys):
    assert main(["snapshot-info", str(tmp_path / "\x1bSECRET")]) == 2
    output = capsys.readouterr()
    assert (
        "\x1b" not in output.err
        and "SECRET" not in output.err
        and "Traceback" not in output.err
    )
    root, _ = make_repo(tmp_path)
    assert (
        main(
            [
                "snapshot",
                str(root),
                "--repo-id",
                "demo/project",
                "--out",
                str(root / "snapshot.json"),
            ]
        )
        == 2
    )
    assert not (root / "snapshot.json").exists()


def test_isolated_demo(tmp_path, monkeypatch):
    untouched = tmp_path / "real-store"
    monkeypatch.setenv("HUBGRARD_APPROVAL_DIR", str(untouched))
    result = run_demo(str(tmp_path / "demo"))
    assert result["status"] == "passed"
    assert not untouched.exists()
    stages = {s["stage"]: s for s in result["stages"]}
    assert stages["modified"]["new_actions"] == 1
    assert stages["modified"]["permission_increases"] == 0
    assert stages["cosmetic"]["context_changes"] == 0
    assert stages["broad"]["decision"] == "BLOCKED"
    assert stages["expired"]["approval_status"] == "EXPIRED"
