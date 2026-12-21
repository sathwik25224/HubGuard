import json

import pytest

from hubgrard.reporting.comparison_report import review

WORKFLOW = """on: push
permissions: {contents: write}
jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python scripts/deploy.py
"""


def repo(tmp_path, name="base", helper="VALUE = 1\n"):
    root = tmp_path / name
    for path, text in {
        ".github/workflows/release.yml": WORKFLOW,
        "scripts/deploy.py": "import release_utils\n",
        "scripts/release_utils.py": helper,
    }.items():
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
    return root


def test_imported_helper_change(tmp_path):
    base = repo(tmp_path)
    head = repo(tmp_path, "head", "VALUE = 2\n")
    result = review(str(base), str(head), track_dependencies=True)
    assert result["summary"]["permission_increases"] == 0
    changes = result["dependency_review"]["changes"]
    assert len(changes) == 1
    assert changes[0]["path"] == "scripts/release_utils.py"
    assert changes[0]["change_type"] == "modified"
    assert changes[0]["explanatory_path"] == [
        ".github/workflows/release.yml#release",
        "scripts/deploy.py",
        "scripts/release_utils.py",
    ]
    assert changes[0]["affected_permissions"] == ["contents"]


def tracked(root):
    from hubgrard.reporting.context_report import security_snapshot

    return security_snapshot(str(root), "demo/project", track_dependencies=True)


def manifest(root):
    return tracked(root)["contexts"][0]["dependency_manifest"]


def write(root, path, content):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content)
    return file


def test_approved_helper_and_unrelated_readme(tmp_path):
    from hubgrard.approvals.approval_manager import approve
    from hubgrard.approvals.approval_store import ApprovalStore
    from hubgrard.reporting.context_report import security_snapshot
    from hubgrard.reporting.html_report import render_html
    from hubgrard.reporting.json_report import render_review_json
    from hubgrard.reporting.terminal_report import render_terminal

    base, head = repo(tmp_path), repo(tmp_path, "head")
    store = ApprovalStore(str(tmp_path / "approvals"), targets=[str(base)])
    approve(
        security_snapshot(str(base), "demo/project", track_dependencies=True),
        target=str(base),
        store=store,
        workflow=".github/workflows/release.yml",
        job_id="release",
        reviewer="Simulated reviewer",
        reason="Synthetic baseline",
        expires_in="1d",
        confirm=True,
    )
    kwargs = dict(
        repository_id="demo/project",
        approvals_path=str(tmp_path / "approvals"),
        require_approvals=True,
        track_dependencies=True,
    )
    write(head, "README.md", "unrelated")
    unchanged = review(str(base), str(head), **kwargs)
    assert unchanged["approval_review"]["results"][0]["status"] == "VALID"
    original = {p.name: p.read_bytes() for p in (tmp_path / "approvals").iterdir()}
    write(head, "scripts/release_utils.py", "VALUE = 2\n")
    changed = review(str(base), str(head), **kwargs)
    assert changed["decision"] == "REVIEW_REQUIRED"
    assert changed["approval_review"]["results"][0]["status"] == "CONTEXT_CHANGED"
    assert changed["summary"]["permission_increases"] == 0
    assert "scripts/release_utils.py" in render_review_json(changed)
    assert "scripts/release_utils.py" in render_html(changed)
    assert "scripts/release_utils.py" in render_terminal(changed)
    assert original == {
        p.name: p.read_bytes() for p in (tmp_path / "approvals").iterdir()
    }


def test_old_approval_requires_review_with_mandatory_policy(tmp_path):
    from hubgrard.approvals.approval_manager import approve
    from hubgrard.approvals.approval_store import ApprovalStore
    from hubgrard.policy.loader import load_policy
    from hubgrard.reporting.context_report import security_snapshot

    root = repo(tmp_path)
    store = ApprovalStore(str(tmp_path / "approvals"), targets=[str(root)])
    approve(
        security_snapshot(str(root), "demo/project"),
        target=str(root),
        store=store,
        workflow=".github/workflows/release.yml",
        job_id="release",
        reviewer="Simulated",
        reason="Old snapshot",
        expires_in="1d",
        confirm=True,
    )
    policy = dict(load_policy("approval"), require_dependency_tracking=True)
    file = write(tmp_path, "policy.json", json.dumps(policy))
    result = review(
        None,
        str(root),
        repository_id="demo/project",
        approvals_path=str(tmp_path / "approvals"),
        policy_path=str(file),
    )
    assert result["decision"] == "REVIEW_REQUIRED"
    assert result["approval_review"]["results"][0]["status"] == "CONTEXT_CHANGED"
    assert result["dependency_review"]["head"][0]["analysis_status"] == "complete"
    write(
        root,
        "scripts/deploy.py",
        'import importlib\nimportlib.import_module("release_utils")\n',
    )
    result = review(
        None,
        str(root),
        repository_id="demo/project",
        approvals_path=str(tmp_path / "approvals"),
        policy_path=str(file),
    )
    assert result["decision"] == "INCOMPLETE"


def test_shared_helpers_cycles_and_unrelated_job(tmp_path):
    root = repo(tmp_path)
    write(root, "scripts/deploy.py", "import a\nimport b\n")
    write(root, "scripts/a.py", "import release_utils\n")
    write(root, "scripts/b.py", "import release_utils\n")
    write(root, "scripts/release_utils.py", "import a\n")
    data = manifest(root)
    assert data["analysis_status"] == "complete"
    from hubgrard.dependencies.manifest import shortest

    chain, other = shortest(data, "scripts/release_utils.py")
    assert chain == [
        ".github/workflows/release.yml#release",
        "scripts/deploy.py",
        "scripts/a.py",
        "scripts/release_utils.py",
    ]
    assert other == 1
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW
        + "  other:\n    permissions: {}\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo done\n",
    )
    before = tracked(root)["contexts"]
    write(root, "scripts/release_utils.py", "import a\n# changed\n")
    after = tracked(root)["contexts"]
    assert before[0]["job_id"] == "other"
    assert before[0]["context_fingerprint"] == after[0]["context_fingerprint"]
    assert before[1]["context_fingerprint"] != after[1]["context_fingerprint"]


def test_nested_local_actions(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace(
            "run: python scripts/deploy.py", "uses: ./.github/actions/outer"
        ),
    )
    write(
        root,
        ".github/actions/outer/action.yml",
        "runs:\n  using: composite\n  steps:\n    - uses: ./.github/actions/inner\n",
    )
    write(
        root,
        ".github/actions/inner/action.yml",
        'runs:\n  using: composite\n  steps:\n    - run: python "${{ github.action_path }}/deploy.py"\n      shell: bash\n',
    )
    write(root, ".github/actions/inner/deploy.py", "import helper\n")
    write(root, ".github/actions/inner/helper.py", "VALUE = 1\n")
    data = manifest(root)
    assert data["analysis_status"] == "complete"
    assert ".github/actions/inner/helper.py" in {n["path"] for n in data["nodes"]}


def test_checkout_path_and_defaults(tmp_path):
    root = repo(tmp_path)
    workflow = (
        WORKFLOW.replace(
            "jobs:", "defaults:\n  run:\n    working-directory: source/scripts\njobs:"
        )
        .replace(
            "- uses: actions/checkout@v4",
            "- uses: actions/checkout@v4\n        with: {path: source}",
        )
        .replace("python scripts/deploy.py", "python deploy.py")
    )
    write(root, ".github/workflows/release.yml", workflow)
    assert manifest(root)["analysis_status"] == "complete"


def test_local_reusable(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        "on: push\npermissions: {contents: write}\njobs:\n  release:\n    uses: ./.github/workflows/called.yml\n",
    )
    write(
        root,
        ".github/workflows/called.yml",
        WORKFLOW.replace("on: push", "on: workflow_call"),
    )
    result = tracked(root)
    assert result["analysis_status"] == "complete"
    data = next(
        c["dependency_manifest"]
        for c in result["contexts"]
        if c["workflow"].endswith("/release.yml")
    )
    assert "scripts/release_utils.py" in {n["path"] for n in data["nodes"]}


def test_explicit_manifest_and_dockerfile(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace(
            "python scripts/deploy.py",
            "python -m pip install -r requirements.txt\n      - run: docker build -f Dockerfile .",
        ),
    )
    write(root, "requirements.txt", "-r requirements/base.txt\n")
    write(root, "requirements/base.txt", "example-package==1.0\n")
    write(root, "Dockerfile", "FROM scratch\n")
    data = manifest(root)
    assert data["analysis_status"] == "complete"
    assert {n["path"] for n in data["nodes"]} == {
        "requirements.txt",
        "requirements/base.txt",
        "Dockerfile",
    }


def test_python_module_and_relative_package_import(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("python scripts/deploy.py", "python -m scripts.deploy"),
    )
    write(root, "scripts/__init__.py", "")
    write(root, "scripts/deploy.py", "from . import release_utils\n")
    data = manifest(root)
    assert data["analysis_status"] == "complete"
    assert "scripts/release_utils.py" in {n["path"] for n in data["nodes"]}


@pytest.mark.parametrize(
    "replacement,issue",
    [
        ("python ../outside.py", "unsafe_dependency_path"),
        ("python /etc/passwd", "unsafe_dependency_path"),
        ("python $SCRIPT", "unsupported_shell_form"),
        (
            "echo code > generated.py\n      - run: python generated.py",
            "unsupported_shell_form",
        ),
        ("python missing.py", "missing_dependency"),
    ],
)
def test_unsupported_commands(tmp_path, replacement, issue):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("python scripts/deploy.py", replacement),
    )
    data = manifest(root)
    assert data["analysis_status"] == "incomplete"
    assert issue in data["issues"]


@pytest.mark.parametrize(
    "edit",
    [
        lambda s: s.replace("      - uses: actions/checkout@v4\n", ""),
        lambda s: (
            s.replace("      - uses: actions/checkout@v4\n", "")
            + "      - uses: actions/checkout@v4\n"
        ),
        lambda s: s.replace(
            "- uses: actions/checkout@v4",
            "- uses: actions/checkout@v4\n        with: {ref: other}",
        ),
        lambda s: s.replace("- run:", "- uses: actions/checkout@v4\n      - run:"),
    ],
)
def test_absent_or_unsupported_checkout(tmp_path, edit):
    root = repo(tmp_path)
    write(root, ".github/workflows/release.yml", edit(WORKFLOW))
    assert manifest(root)["analysis_status"] == "incomplete"


def test_symlink_and_special_file(tmp_path):
    import os

    root = repo(tmp_path)
    file = root / "scripts/release_utils.py"
    file.unlink()
    file.symlink_to("/etc/passwd")
    assert manifest(root)["analysis_status"] == "incomplete"
    file.unlink()
    os.mkfifo(file)
    assert manifest(root)["analysis_status"] == "incomplete"


def test_dynamic_import_alias(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        "scripts/deploy.py",
        'from importlib import import_module as load\nload("release_utils")\n',
    )
    assert manifest(root)["analysis_status"] == "incomplete"


def test_limits_and_provider_contract(tmp_path):
    from hubgrard.dependencies.provider import DiskProvider, Limits
    from hubgrard.models import InputError

    root = repo(tmp_path)
    provider = DiskProvider(str(root), Limits(file_bytes=16, scan_bytes=16))
    try:
        assert provider.list("scripts") == ["deploy.py", "release_utils.py"]
        assert provider.stat("scripts/deploy.py").kind == "file"
        with pytest.raises(InputError, match="byte limit"):
            provider.read("scripts/deploy.py")
        assert provider.read("scripts/release_utils.py") == b"VALUE = 1\n"
        write(root, "scripts/extra.py", "1234567")
        with pytest.raises(InputError, match="byte limit"):
            provider.read("scripts/extra.py")
    finally:
        provider.close()


def test_graph_limits(tmp_path):
    from hubgrard.dependencies.graph import Tracker
    from hubgrard.dependencies.provider import DiskProvider, Limits
    from hubgrard.parser import entries, parse_yaml

    root = repo(tmp_path)
    parsed = entries(parse_yaml(WORKFLOW.encode()))
    job = entries(entries(parsed["jobs"][1])["release"][1])
    for limits in (
        Limits(depth=1),
        Limits(nodes=1),
        Limits(edges=1),
        Limits(operations=1),
    ):
        provider = DiskProvider(str(root), limits)
        try:
            result = Tracker(provider).build(
                ".github/workflows/release.yml",
                "release",
                parsed,
                job,
                {"contents": "write"},
            )
            assert result["analysis_status"] == "incomplete"
            assert any("limit" in issue for issue in result["issues"])
        finally:
            provider.close()


def test_deletion_and_stable_order(tmp_path):
    base, head = repo(tmp_path), repo(tmp_path, "head")
    (head / "scripts/deploy.py").unlink()
    a = review(str(base), str(head), track_dependencies=True)
    b = review(str(base), str(head), track_dependencies=True)
    assert a == b
    assert a["decision"] == "INCOMPLETE"
    assert any(c["change_type"] == "removed" for c in a["dependency_review"]["changes"])
    assert any(
        c["change_type"] == "unresolved_transition"
        for c in a["dependency_review"]["changes"]
    )


def test_no_raw_scripts_or_inputs_in_report(tmp_path):
    root = repo(tmp_path)
    write(root, "scripts/release_utils.py", 'SECRET = "NEVER_OUTPUT_THIS"\n')
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace(
            "python scripts/deploy.py", "python scripts/deploy.py VERY_PRIVATE_ARGUMENT"
        ),
    )
    data = review(None, str(root), track_dependencies=True)
    encoded = json.dumps(data)
    assert "NEVER_OUTPUT_THIS" not in encoded
    assert "VERY_PRIVATE_ARGUMENT" not in encoded


@pytest.mark.parametrize(
    "source",
    [
        'import sys as other\nother.path.append("hidden")\n',
        'from pathlib import Path\nPath("generated.py").write_text("pass")\n',
        'open("generated.py", "w")\n',
        'import subprocess\nsubprocess.run(["python", "hidden.py"])\n',
        'import importlib as loader\nloader.import_module("hidden")\n',
        "from . import helper\n",
    ],
)
def test_ambiguous_python_never_complete(tmp_path, source):
    root = repo(tmp_path)
    write(root, "scripts/deploy.py", source)
    assert manifest(root)["analysis_status"] == "incomplete"


def test_environment_search_path(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("jobs:", "env: {PYTHONPATH: hidden}\njobs:"),
    )
    assert "custom_python_search_path" in manifest(root)["issues"]


def test_missing_shared_file_keeps_failure_status(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace(
            "python scripts/deploy.py",
            "python absent.py\n      - run: python absent.py",
        ),
    )
    data = manifest(root)
    assert data["analysis_status"] == "incomplete"
    assert all(e["status"] == "missing" for e in data["edges"])


def test_shell_source_from_checkout_subdirectory(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace(
            "- uses: actions/checkout@v4",
            "- uses: actions/checkout@v4\n        with: {path: source}",
        ).replace(
            "python scripts/deploy.py",
            "bash source/scripts/run.sh\n        working-directory: .",
        ),
    )
    write(root, "scripts/run.sh", "python source/scripts/deploy.py\n")
    # The nested shell still executes in workspace root, outside checkout root.
    # Its source-prefixed path must map to the same repository, not a nested source directory.
    data = manifest(root)
    assert data["analysis_status"] == "complete"


def test_dependency_manifest_tampering_rejected(tmp_path):
    from copy import deepcopy

    from hubgrard.context.context_validator import validate_context
    from hubgrard.context.fingerprint import combined
    from hubgrard.dependencies.manifest import seal
    from hubgrard.models import InputError

    context = tracked(repo(tmp_path))["contexts"][0]
    for mutate in (
        lambda c: c["dependency_manifest"]["nodes"][0].update(digest="0" * 64),
        lambda c: c["components"].pop("file_dependencies"),
        lambda c: c.update(schema_version="1.0"),
    ):
        value = deepcopy(context)
        mutate(value)
        with pytest.raises(InputError):
            validate_context(value)
    value = deepcopy(context)
    value["dependency_manifest"]["edges"][0]["target"] = "../escape"
    value["dependency_manifest"] = seal(value["dependency_manifest"])
    value["components"]["file_dependencies"] = value["dependency_manifest"]["digest"]
    value["context_fingerprint"] = combined(value)
    with pytest.raises(InputError):
        validate_context(value)


def test_symlink_ancestor_and_provider_root(tmp_path):
    from hubgrard.dependencies.provider import DiskProvider
    from hubgrard.models import InputError

    root = repo(tmp_path)
    (tmp_path / "alias").symlink_to(root, target_is_directory=True)
    with pytest.raises(InputError):
        DiskProvider(str(tmp_path / "alias"))
    (root / "linked").symlink_to(root / "scripts", target_is_directory=True)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("scripts/deploy.py", "linked/deploy.py"),
    )
    assert manifest(root)["analysis_status"] == "incomplete"


@pytest.mark.parametrize(
    "metadata",
    [
        "runs: {using: composite, using: docker}\n",
        "runs: !custom {}\n",
        "runs: &x {using: composite, steps: *x}\n",
        "runs: {}\n---\nruns: {}\n",
        "runs:\n  <<: {}\n",
    ],
)
def test_local_action_reuses_yaml_guards(tmp_path, metadata):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("run: python scripts/deploy.py", "uses: ./action"),
    )
    write(root, "action/action.yml", metadata)
    assert manifest(root)["analysis_status"] == "incomplete"


def test_block_precedence(tmp_path):
    base, head = repo(tmp_path), repo(tmp_path, "head", "VALUE = 2\n")
    write(
        head,
        ".github/workflows/release.yml",
        WORKFLOW.replace("{contents: write}", "write-all"),
    )
    result = review(str(base), str(head), track_dependencies=True)
    assert result["decision"] == "BLOCKED"


def test_cli_snapshot_compare_verify(tmp_path, capsys):
    from hubgrard.cli import main

    base, head = repo(tmp_path), repo(tmp_path, "head", "VALUE = 2\n")
    assert (
        main(
            [
                "compare",
                str(base),
                str(head),
                "--track-dependencies",
                "--format",
                "json",
            ]
        )
        == 1
    )
    result = json.loads(capsys.readouterr().out)
    assert result["decision"] == "REVIEW_REQUIRED"
    assert (
        main(
            [
                "snapshot",
                str(base),
                "--repo-id",
                "demo/project",
                "--track-dependencies",
                "--out",
                str(tmp_path / "snapshot.json"),
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        json.loads((tmp_path / "snapshot.json").read_text())["contexts"][0][
            "schema_version"
        ]
        == "1.1"
    )
    assert (
        main(
            [
                "verify",
                str(head),
                "--repo-id",
                "demo/project",
                "--approvals",
                str(tmp_path / "store"),
                "--track-dependencies",
                "--format",
                "json",
            ]
        )
        == 1
    )
    capsys.readouterr()
    (head / "scripts/deploy.py").unlink()
    assert (
        main(
            [
                "compare",
                str(base),
                str(head),
                "--track-dependencies",
                "--format",
                "json",
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out)["decision"] == "INCOMPLETE"


@pytest.mark.parametrize(
    "replacement",
    [
        "run: [python, scripts/deploy.py]",
        "run: python scripts/deploy.py\n        working-directory: [scripts]",
        "run: python scripts/deploy.py\n        shell: [bash]",
    ],
)
def test_malformed_execution_fields(tmp_path, replacement):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("run: python scripts/deploy.py", replacement),
    )
    assert review(None, str(root), track_dependencies=True)["decision"] == "INCOMPLETE"


@pytest.mark.parametrize(
    "replacement",
    [
        "uses: actions/checkout@v4\n        with: {path: [source]}",
        "uses: actions/checkout@v4\n        with: [source]",
        "uses: actions/checkout@${{ inputs.version }}",
    ],
)
def test_malformed_checkout(tmp_path, replacement):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("uses: actions/checkout@v4", replacement),
    )
    assert manifest(root)["analysis_status"] == "incomplete"


def test_provider_cumulative_usage_across_jobs(tmp_path):
    from hubgrard.dependencies.graph import Tracker
    from hubgrard.dependencies.provider import DiskProvider, Limits
    from hubgrard.parser import entries, parse_yaml

    root = repo(tmp_path)
    write(root, "one.py", "x = 1\n")
    write(root, "two.py", "x = 2\n")
    provider = DiskProvider(str(root), Limits(scan_bytes=10))
    tracker = Tracker(provider)
    try:
        for name in ("one", "two"):
            parsed = entries(
                parse_yaml(
                    WORKFLOW.replace(
                        "python scripts/deploy.py", f"python {name}.py"
                    ).encode()
                )
            )
            body = entries(entries(parsed["jobs"][1])["release"][1])
            data = tracker.build(
                ".github/workflows/release.yml",
                name,
                parsed,
                body,
                {"contents": "write"},
            )
            assert data["analysis_status"] == (
                "complete" if name == "one" else "incomplete"
            )
        assert "dependency_byte_limit" in data["issues"]
        assert provider.bytes_read == 6
    finally:
        provider.close()


def test_large_python_and_shell_are_bounded(tmp_path):
    root = repo(tmp_path)
    for path, content in [
        ("scripts/deploy.py", "(" * 41 + "1" + ")" * 41),
        ("scripts/deploy.py", "x=1\n" * 6000),
    ]:
        write(root, path, content)
        assert manifest(root)["analysis_status"] == "incomplete"
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("python scripts/deploy.py", "bash scripts/run.sh"),
    )
    write(root, "scripts/run.sh", "echo ok\n" * 20001)
    assert "shell_limit" in manifest(root)["issues"]


def test_docker_build_context_explicitly_unresolved(tmp_path):
    root = repo(tmp_path)
    write(
        root,
        ".github/workflows/release.yml",
        WORKFLOW.replace("python scripts/deploy.py", "docker build -f Dockerfile ."),
    )
    write(root, "Dockerfile", "FROM scratch\nCOPY script.py /script.py\n")
    data = manifest(root)
    assert "unsupported_docker_context" in data["issues"]
    assert {n["path"] for n in data["nodes"]} == {"Dockerfile"}


def test_no_tracking_retains_previous_context(tmp_path):
    from hubgrard.reporting.context_report import security_snapshot

    root = repo(tmp_path)
    result = review(None, str(root))
    assert result["schema_version"] == "3.2"
    assert "dependency_review" not in result
    before = security_snapshot(str(root), "demo/project")["contexts"][0]
    write(root, "scripts/release_utils.py", "VALUE = 42\n")
    assert before == security_snapshot(str(root), "demo/project")["contexts"][0]
