import os
import subprocess

WORKFLOW = """on: push
permissions: {contents: LEVEL}
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""


def git(root, *args, timestamp=1700000000):
    env = {
        **os.environ,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "Synthetic",
        "GIT_AUTHOR_EMAIL": "synthetic@example.invalid",
        "GIT_COMMITTER_NAME": "Synthetic",
        "GIT_COMMITTER_EMAIL": "synthetic@example.invalid",
        "GIT_AUTHOR_DATE": f"{timestamp} +0000",
        "GIT_COMMITTER_DATE": f"{timestamp} +0000",
    }
    return (
        subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", "-C", str(root), *args],
            env=env,
            stderr=subprocess.DEVNULL,
        )
        .decode()
        .strip()
    )


def commit(root, level, *, timestamp=1700000000, filename="ci.yml", text=None):
    file = root / ".github/workflows" / filename
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(WORKFLOW.replace("LEVEL", level) if text is None else text)
    git(root, "add", "--all")
    git(
        root,
        "commit",
        "--allow-empty",
        "-qm",
        "Synthetic history fixture",
        timestamp=timestamp,
    )
    return git(root, "rev-parse", "HEAD")


def repository(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    return root


def test_permission_timeline_uses_committed_objects_and_first_parent(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    ids = [
        commit(root, level, timestamp=1700000000 + i)
        for i, level in enumerate(("read", "write", "write", "read"))
    ]
    (root / ".github/workflows/ci.yml").write_text("on: [\n")
    before = git(root, "status", "--porcelain=v1"), (root / ".git/index").read_bytes()
    result = history(str(root), last=100)
    assert [c["commit_id"] for c in result["commits"]] == ids
    assert result["commits"][1]["events"][0]["change_type"] == "PERMISSION_INCREASED"
    assert result["commits"][2]["events"] == []
    assert result["commits"][3]["events"][0]["change_type"] == "PERMISSION_REDUCED"
    assert result["commits"][1]["events"][0]["commit_id"] == ids[1]
    assert before == (
        git(root, "status", "--porcelain=v1"),
        (root / ".git/index").read_bytes(),
    )
    assert git(root, "rev-parse", "HEAD") == ids[-1]


def test_true_root_and_truncated_range(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    first = commit(root, "write")
    data = history(str(root), last=1)
    assert data["boundary"]["kind"] == "true_root"
    assert data["commits"][0]["events"][0]["change_type"] == "PERMISSION_ADDED"
    assert data["open_grants"][0]["level_origin"] == "observed_change"
    second = commit(root, "write", timestamp=1700000001)
    data = history(str(root), last=1)
    assert data["boundary"]["baseline_commit_id"] == first
    assert [c["commit_id"] for c in data["commits"]] == [second]
    assert data["commits"][0]["events"] == []
    assert (
        data["open_grants"][0]["level_origin"]
        == "present_at_earliest_available_snapshot"
    )
    assert data["open_grants"][0]["first_observed_commit"] == first


def test_shallow_boundary_never_invents_introduction(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    commit(root, "read")
    head = commit(root, "write", timestamp=1700000001)
    (root / ".git/shallow").write_text(head + "\n")
    data = history(str(root))
    assert data["boundary"]["kind"] == "shallow"
    assert data["exit_code"] == 2 and data["commits"][0]["events"] == []
    assert (
        data["open_grants"][0]["level_origin"]
        == "present_at_earliest_available_snapshot"
    )


def test_missing_parent_never_invents_root(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    parent = commit(root, "read")
    commit(root, "write", timestamp=1700000001)
    (root / ".git/objects" / parent[:2] / parent[2:]).unlink()
    data = history(str(root))
    assert data["boundary"]["kind"] == "missing_parent"
    assert data["exit_code"] == 2 and data["summary"]["events"] == 0


def test_merge_attribution_and_skewed_timestamps(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    first = commit(root, "read")
    git(root, "checkout", "-qb", "side")
    side = commit(root, "write", timestamp=1700000050)
    git(root, "checkout", "-q", "main")
    middle = commit(root, "read", timestamp=1700000001)
    git(root, "merge", "--no-ff", "--no-edit", "side", timestamp=1690000000)
    merge = git(root, "rev-parse", "HEAD")
    data = history(str(root))
    assert [c["commit_id"] for c in data["commits"]] == [first, middle, merge]
    assert side not in [c["commit_id"] for c in data["commits"]]
    assert data["commits"][-1]["parent_count"] == 2
    assert data["commits"][-1]["events"][0]["commit_id"] == merge
    assert data["commits"][-1]["timestamp"] < data["commits"][0]["timestamp"]


def test_detached_and_annotated_refs(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    first = commit(root, "read")
    git(root, "tag", "-am", "Synthetic tag", "v1")
    git(root, "checkout", "--detach", "-q", first)
    assert history(str(root))["resolved_ref"] == first
    assert history(str(root), ref="v1")["resolved_ref"] == first
    git(root, "pack-refs", "--all")
    assert history(str(root), ref="refs/tags/v1")["resolved_ref"] == first


def test_failed_scan_breaks_continuity_and_no_false_resolution(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    first = commit(root, "write")
    commit(root, "", text="on: [\n", timestamp=1700000001)
    recovered = commit(root, "read", timestamp=1700000002)
    commit(root, "read", timestamp=1700000003)
    data = history(str(root))
    assert data["exit_code"] == 2 and data["summary"]["gaps"] == 2
    assert all(c["events"] == [] for c in data["commits"][1:])
    grant = data["open_grants"][0]
    assert grant["first_observed_commit"] == first
    assert grant["level_since_commit"] == recovered
    assert grant["level_origin"] == "present_at_earliest_available_snapshot"


def test_rename_is_remove_add_and_cache_is_path_bound(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    commit(root, "read")
    (root / ".github/workflows/ci.yml").rename(root / ".github/workflows/new name.yml")
    git(root, "add", "--all")
    git(root, "commit", "-qm", "Synthetic rename")
    data = history(str(root))
    assert {e["change_type"] for e in data["commits"][1]["events"]} == {
        "PERMISSION_ADDED",
        "PERMISSION_REMOVED",
    }
    assert data["cache"]["workflow_analyses"] == 2


def test_symlink_workflow_and_submodule_are_rejected(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    first = commit(root, "read")
    file = root / ".github/workflows/ci.yml"
    file.unlink()
    file.symlink_to("/etc/passwd")
    git(root, "add", "--all")
    git(root, "commit", "-qm", "Synthetic symlink")
    assert history(str(root), last=1)["exit_code"] == 2
    file.unlink()
    git(
        root,
        "update-index",
        "--add",
        "--cacheinfo",
        f"160000,{first},.github/workflows/ci.yml",
    )
    git(root, "commit", "-qm", "Synthetic gitlink")
    assert history(str(root), last=1)["exit_code"] == 2


def test_repeated_blobs_reuse_sanitized_analysis(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    for i, level in enumerate(("read", "write", "write", "read")):
        commit(root, level, timestamp=1700000000 + i)
    data = history(str(root))
    assert data["cache"] == {"workflow_analyses": 2, "workflow_reuses": 2}


def test_unusual_filename_and_html_security(tmp_path):
    import json
    from html.parser import HTMLParser

    from hubgrard.history.timeline import history
    from hubgrard.reporting.history_report import render

    root = repository(tmp_path)
    commit(root, "read", filename='weird <img onerror="x"> & ü.yml')
    data = history(str(root))
    html = render(data, "html")
    assert "&lt;img" in html and "<img" not in html
    assert str(root) not in json.dumps(data)

    class Inspector(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = set()
            self.links = []
            self.tags = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            self.tags.append(tag)
            if "id" in attrs:
                self.ids.add(attrs["id"])
            if "href" in attrs:
                self.links.append(attrs["href"])
            assert not any(k.startswith("on") or k == "style" for k in attrs)

    parsed = Inspector()
    parsed.feed(html)
    assert all(h.startswith("#") and h[1:] in parsed.ids for h in parsed.links)
    assert not {"script", "img", "link", "iframe", "object"} & set(parsed.tags)
    assert {"details", "summary", "caption"} <= set(parsed.tags)
    assert "connect-src 'none'" in html


def test_control_filename_explicitly_incomplete(tmp_path):
    from hubgrard.history.timeline import history
    from hubgrard.reporting.history_report import render

    root = repository(tmp_path)
    commit(root, "read", filename="evil\x1b\n.yml")
    data = history(str(root))
    assert data["exit_code"] == 2
    assert "\x1b" not in render(data)
    assert "\x1b" not in render(data, "html")


def test_invalid_refs_and_counts(tmp_path):
    import pytest

    from hubgrard.history.timeline import history
    from hubgrard.models import InputError

    root = repository(tmp_path)
    commit(root, "read")
    for ref in (
        "--all",
        "HEAD~1",
        "HEAD^{tree}",
        "../../etc/passwd",
        "main; touch x",
        "missing",
        "main\n",
    ):
        with pytest.raises(InputError):
            history(str(root), ref=ref)
    for count in (0, -1, 1001, True, "1"):
        with pytest.raises(InputError):
            history(str(root), last=count)


def test_unsafe_metadata_rejected(tmp_path):
    import pytest

    from hubgrard.history.timeline import history
    from hubgrard.models import InputError

    root = repository(tmp_path)
    commit(root, "read")
    alternate = root / ".git/objects/info/alternates"
    alternate.write_text("/private/object/store\n")
    with pytest.raises(InputError):
        history(str(root))
    alternate.unlink()
    (root / ".git/objects/hostile").symlink_to("/etc/passwd")
    with pytest.raises(InputError):
        history(str(root))


def test_config_hooks_environment_and_replacements_cannot_influence_reader(
    tmp_path, monkeypatch
):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    first = commit(root, "read")
    second = commit(root, "write", timestamp=1700000001)
    git(root, "replace", second, first)
    marker = tmp_path / "marker"
    config = root / ".git/config"
    config.write_text(
        config.read_text()
        + f"\n[include]\npath = /never/read/this\n[core]\nfsmonitor = touch {marker}\n[alias]\ncat-file = !touch {marker}\n"
    )
    monkeypatch.setenv("GIT_OBJECT_DIRECTORY", "/never/read/objects")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.fsmonitor")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", f"touch {marker}")
    data = history(str(root))
    assert data["commits"][-1]["events"][0]["current_access"] == "write"
    assert not marker.exists()


def test_metadata_and_worktree_bytes_unchanged(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    commit(root, "read")
    (root / "untracked.txt").write_text("private untracked data")

    def state():
        return {
            str(p.relative_to(root)): (
                p.read_bytes(),
                p.stat().st_mtime_ns,
                p.stat().st_mode,
            )
            for p in root.rglob("*")
            if p.is_file()
        }

    before = state()
    history(str(root))
    assert state() == before


def test_optional_dependencies_use_committed_blobs(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    (root / "scripts").mkdir()
    (root / "scripts/task.py").write_text("VALUE = 1\n")
    text = WORKFLOW.replace("LEVEL", "write") + "      - run: python scripts/task.py\n"
    commit(root, "", text=text)
    (root / "scripts/task.py").write_text("VALUE = 2\n")
    commit(root, "", text=text, timestamp=1700000001)
    (root / "scripts/task.py").write_text('raise Exception("never import target")\n')
    data = history(str(root), track_dependencies=True)
    last = data["commits"][-1]
    assert last["events"] == []
    assert [(r["path"], r["change_type"]) for r in last["dependency_changes"]] == [
        ("scripts/task.py", "modified")
    ]
    assert last["decision"] == "REVIEW_REQUIRED"
    assert data["cache"]["workflow_analyses"] == 2


def test_unknown_interval_and_absent_permissions(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    commit(root, "write")
    commit(
        root,
        "",
        text=WORKFLOW.replace("permissions: {contents: LEVEL}\n", ""),
        timestamp=1700000001,
    )
    commit(root, "write", timestamp=1700000002)
    data = history(str(root))
    assert (
        next(e for e in data["commits"][-1]["events"] if e["scope"] == "contents")[
            "change_type"
        ]
        == "UNKNOWN_TO_EXPLICIT_WRITE"
    )
    assert (
        data["open_grants"][0]["level_origin"]
        == "present_at_earliest_available_snapshot"
    )
    commit(
        root, "", text=WORKFLOW.replace("{contents: LEVEL}", "{}"), timestamp=1700000003
    )
    data = history(str(root))
    assert data["open_grants"] == []
    assert data["commits"][-1]["events"][0]["current_access"] == "none"


def test_policy_outcomes_match_current_comparison(tmp_path):
    from hubgrard.history.timeline import history
    from hubgrard.reporting.comparison_report import review

    root = repository(tmp_path)
    commit(root, "read")
    commit(root, "write", timestamp=1700000001)
    base = tmp_path / "base"
    head = tmp_path / "head"
    for directory, level in [(base, "read"), (head, "write")]:
        file = directory / ".github/workflows/ci.yml"
        file.parent.mkdir(parents=True)
        file.write_text(WORKFLOW.replace("LEVEL", level))
    expected = review(str(base), str(head))
    actual = history(str(root))["commits"][-1]
    assert actual["decision"] == expected["decision"]
    assert actual["policy_results"] == expected["policy_results"]


def test_limits_and_missing_blobs_fail_closed(tmp_path, monkeypatch):
    import pytest

    from hubgrard.history import reader
    from hubgrard.history.timeline import history
    from hubgrard.models import InputError

    root = repository(tmp_path)
    commit(root, "read")
    oid = git(root, "rev-parse", "HEAD:.github/workflows/ci.yml")
    (root / ".git/objects" / oid[:2] / oid[2:]).unlink()
    assert history(str(root))["exit_code"] == 2
    monkeypatch.setattr(reader, "MAX_SECONDS", -1)
    with pytest.raises(InputError):
        history(str(root))


def test_cli_json_html_filters_and_output_safety(tmp_path, capsys):
    import json

    from hubgrard.cli import main

    root = repository(tmp_path)
    commit(root, "read")
    assert main(["history", str(root), "--scope", "contents"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["events"] == 1
    output = tmp_path / "history.html"
    assert (
        main(["history", str(root), "--format", "html", "--output", str(output)]) == 0
    )
    assert output.exists()
    assert main(["history", str(root), "--output", str(root / "bad.json")]) == 2
    assert not (root / "bad.json").exists()
    assert main(["history", str(root), "--output", str(output)]) == 2
    assert main(["history", str(root), "--ref", "HEAD~1"]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_no_raw_commit_messages_scripts_inputs_or_environment(tmp_path):
    import json

    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    text = (
        WORKFLOW.replace("LEVEL", "read")
        + "      - run: echo PRIVATE_COMMAND\n        env: {SECRET: PRIVATE_ENV}\n"
    )
    commit(root, "", text=text)
    git(root, "commit", "--allow-empty", "-qm", "PRIVATE_COMMIT_MESSAGE")
    assert "PRIVATE_" not in json.dumps(history(str(root)))


def test_approval_policies_and_in_target_policy_are_not_silently_ignored(tmp_path):
    import json

    import pytest

    from hubgrard.history.timeline import history
    from hubgrard.models import InputError
    from hubgrard.policy.loader import load_policy

    root = repository(tmp_path)
    commit(root, "read")
    policy = load_policy()
    policy["require_dependency_tracking"] = True
    outside = tmp_path / "policy.json"
    outside.write_text(json.dumps(policy))
    with pytest.raises(InputError, match="Approval-aware"):
        history(str(root), policy_path=str(outside))
    inside = root / "policy.json"
    inside.write_text(json.dumps(load_policy()))
    with pytest.raises(InputError, match="outside"):
        history(str(root), policy_path=str(inside))


def test_tampered_report_edges_totals_and_metadata_rejected(tmp_path):
    from copy import deepcopy

    import pytest

    from hubgrard.history.timeline import history
    from hubgrard.models import InputError
    from hubgrard.reporting.history_report import validate

    root = repository(tmp_path)
    commit(root, "read")
    commit(root, "write", timestamp=1700000001)
    data = history(str(root))
    for mutation in (
        lambda d: d["summary"].update(events=900),
        lambda d: d["commits"][1].update(parent_id="0" * 40),
        lambda d: d["commits"][1].update(analysis_status="incomplete"),
        lambda d: d["commits"][0]["events"][0].update(commit_id="0" * 40),
    ):
        value = deepcopy(data)
        mutation(value)
        with pytest.raises(InputError):
            validate(value)


def test_discovery_rejects_oversized_workflow_and_redirected_repository(tmp_path):
    import pytest

    from hubgrard.history.timeline import history
    from hubgrard.models import InputError

    root = repository(tmp_path)
    commit(root, "", text="#" * (256 * 1024 + 1))
    assert history(str(root))["exit_code"] == 2
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with pytest.raises(InputError):
        history(str(alias))
    redirected = tmp_path / "redirected"
    redirected.mkdir()
    (redirected / ".git").write_text(f"gitdir: {root}/.git\n")
    with pytest.raises(InputError):
        history(str(redirected))


def test_repeated_blob_100_commits_and_filtered_policy_is_not_bypassed(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    for i in range(100):
        commit(root, "write", timestamp=1700000000 + i)
    data = history(str(root), last=100, scope="packages")
    assert data["cache"] == {"workflow_analyses": 1, "workflow_reuses": 99}
    assert data["summary"]["commits"] == 100 and data["summary"]["events"] == 0
    assert data["commits"][0]["policy_results"]
    assert data["open_grants"] == []


def test_generation_and_rendering_do_not_open_sockets(tmp_path, monkeypatch):
    import socket

    from hubgrard.history.timeline import history
    from hubgrard.reporting.history_report import render

    root = repository(tmp_path)
    commit(root, "read")

    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected network use")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    data = history(str(root))
    assert render(data) == render(history(str(root)))
    assert "<script" not in render(data, "html")


def test_current_unknown_defaults_are_not_empty_known_access(tmp_path):
    from hubgrard.history.timeline import history

    root = repository(tmp_path)
    commit(root, "", text=WORKFLOW.replace("permissions: {contents: LEVEL}\n", ""))
    data = history(str(root))
    assert data["open_grants_status"] == "unknown"
    assert data["summary"]["unknown_permissions"] == 1
