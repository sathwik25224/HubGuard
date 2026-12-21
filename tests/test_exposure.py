import json

from hubgrard.comparison.snapshot import build_snapshot

WORKFLOW = """on: push
jobs:
  read_job:
    permissions: {contents: read}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
  write_job:
    permissions: {contents: write, id-token: write}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""


def repo(tmp_path, name="repo", text=WORKFLOW):
    root = tmp_path / name
    file = root / ".github/workflows/ci.yml"
    file.parent.mkdir(parents=True)
    file.write_text(text)
    return root


def test_steps_share_only_their_own_job_grants(tmp_path):
    from hubgrard.exposure.graph import build

    result = build(build_snapshot(str(repo(tmp_path))))
    assert result["summary"]["jobs"] == 2
    assert result["summary"]["steps"] == 2
    assert result["summary"]["declared_grants"] == 3
    steps = [n for n in result["nodes"] if n["kind"] == "step"]
    assert len({s["id"] for s in steps}) == 2
    jobs = {j["job_id"]: j for j in result["jobs"]}
    assert [
        (p["scope"], p["level"])
        for p in jobs["read_job"]["grants"]
        if p["level"] in ("read", "write")
    ] == [("contents", "read")]
    assert [
        (p["scope"], p["level"])
        for p in jobs["write_job"]["grants"]
        if p["level"] in ("read", "write")
    ] == [("contents", "write"), ("id-token", "write")]
    assert result["runtime_evidence"] == "No runtime evidence"


def test_added_step_zero_added_grants(tmp_path):
    from hubgrard.reporting.comparison_report import review

    base = repo(tmp_path, "base")
    head = repo(tmp_path, "head", WORKFLOW + "      - run: echo done\n")
    result = review(str(base), str(head))
    assert result["summary"]["permission_increases"] == 0
    changes = result["exposure"]["changes"]
    assert len(changes) == 2
    assert {c["change_type"] for c in changes} == {"UNCHANGED_GRANT_NEW_STEPS"}
    assert {c["job_id"] for c in changes} == {"write_job"}
    assert {c["new_steps"] for c in changes} == {1}
    assert result["exposure"]["summary"]["shared_step_grants"] == 5


def test_unknown_defaults_and_empty_permissions(tmp_path):
    from hubgrard.exposure.graph import build

    unknown = build(
        build_snapshot(
            str(
                repo(
                    tmp_path,
                    "unknown",
                    WORKFLOW.replace("    permissions: {contents: read}\n", "").replace(
                        "    permissions: {contents: write, id-token: write}\n", ""
                    ),
                )
            )
        )
    )
    assert unknown["summary"]["unknown_permissions"] > 0
    assert unknown["summary"]["potential_resources"] == 0
    assert unknown["summary"]["declared_grants"] == 0
    empty = build(
        build_snapshot(
            str(
                repo(
                    tmp_path,
                    "empty",
                    WORKFLOW.replace("{contents: read}", "{}").replace(
                        "{contents: write, id-token: write}", "{}"
                    ),
                )
            )
        )
    )
    assert empty["summary"]["absent_permissions"] > 0
    assert (
        empty["summary"]["potential_resources"]
        == empty["summary"]["declared_grants"]
        == 0
    )
    assert all(j["known_restrictions"] for j in empty["jobs"])


def test_filters_and_stable_ids(tmp_path):
    from hubgrard.exposure.graph import build

    snapshot = build_snapshot(str(repo(tmp_path)))
    full = build(snapshot)
    subset = build(snapshot, workflow=".github/workflows/ci.yml", job="write_job")
    assert subset["summary"]["jobs"] == 1
    assert subset["summary"]["declared_grants"] == 2
    assert {n["id"] for n in subset["nodes"]} <= {n["id"] for n in full["nodes"]}
    assert all(n["job_id"] in (None, "write_job") for n in subset["nodes"])
    assert full == build(snapshot)


def test_older_snapshot_partial_inventory_and_deduplication(tmp_path):
    from hubgrard.exposure.graph import build

    snapshot = build_snapshot(str(repo(tmp_path)))
    result = build(snapshot.data)
    assert all(j["inventory_status"] == "partial" for j in result["jobs"])
    assert all(s["position"] is None for j in result["jobs"] for s in j["steps"])
    body = snapshot.data["workflows"][0]["jobs"][0]
    body["evidence"].append(dict(body["evidence"][0], id="evidence-" + "0" * 64))
    assert len(build(snapshot.data)["jobs"][0]["steps"]) == 1


def test_no_raw_commands_inputs_names_or_environment(tmp_path):
    from hubgrard.exposure.graph import build

    text = (
        WORKFLOW
        + "      - name: VERY_PRIVATE_NAME\n        run: echo VERY_PRIVATE_COMMAND\n        env: {SECRET: VERY_PRIVATE_ENV}\n"
    )
    result = build(build_snapshot(str(repo(tmp_path, text=text))))
    assert "VERY_PRIVATE" not in json.dumps(result)


def test_disconnected_cross_job_and_duplicate_evidence_rejected(tmp_path):
    from copy import deepcopy

    import pytest

    from hubgrard.exposure.graph import build, totals, validate
    from hubgrard.models import InputError

    result = build(build_snapshot(str(repo(tmp_path))))
    invalid = deepcopy(result)
    step = next(n for n in invalid["nodes"] if n["kind"] == "step")
    invalid["edges"] = [e for e in invalid["edges"] if e["target"] != step["id"]]
    invalid["summary"] = totals(
        invalid["jobs"], len(invalid["nodes"]), len(invalid["edges"])
    )
    with pytest.raises(InputError):
        validate(invalid)
    invalid = deepcopy(result)
    steps = [n for n in invalid["nodes"] if n["kind"] == "step"]
    edge = next(e for e in invalid["edges"] if e["target"] == steps[0]["id"])
    edge["target"] = steps[1]["id"]
    with pytest.raises(InputError):
        validate(invalid)
    invalid = deepcopy(result)
    invalid["nodes"].append(invalid["nodes"][0])
    with pytest.raises(InputError):
        validate(invalid)


def test_dependency_nodes_only_from_evidence(tmp_path):
    from test_dependencies import repo as deps_repo

    from hubgrard.exposure.graph import build

    root = deps_repo(tmp_path)
    plain = build(build_snapshot(str(root)))
    assert not any(n["kind"] == "dependency" for n in plain["nodes"])
    enriched = build(build_snapshot(str(root), track_dependencies=True))
    assert {n["label"] for n in enriched["nodes"] if n["kind"] == "dependency"} == {
        "scripts/deploy.py",
        "scripts/release_utils.py",
    }
    assert all(
        e["relationship"] == "possible_dependency"
        for e in enriched["edges"]
        if e["evidence_type"] == "dependency_manifest"
    )


def test_catalog_levels_and_write_all(tmp_path):
    from hubgrard.exposure.capabilities import catalog
    from hubgrard.exposure.graph import build

    assert set(catalog()["scopes"]["id-token"]) == {"resource", "write"}
    result = build(
        build_snapshot(
            str(repo(tmp_path, text=WORKFLOW.replace("{contents: read}", "write-all")))
        )
    )
    job = next(j for j in result["jobs"] if j["job_id"] == "read_job")
    assert job["declaration"] == "write-all"
    assert any("Broad write-all" in r for r in job["unverified_restrictions"])
    assert len([g for g in job["grants"] if g["resource"]]) == 6
    assert all(
        g["resource"] is None
        for g in job["grants"]
        if g["scope"] not in catalog()["scopes"]
    )
    oidc = next(g for g in job["grants"] if g["scope"] == "id-token")
    assert "cloud access is not established" in oidc["capability"]


def test_html_escaping_totals_and_native_navigation(tmp_path):
    from html.parser import HTMLParser

    from hubgrard.exposure.graph import build
    from hubgrard.reporting.html_report import render_exposure

    root = repo(tmp_path)
    file = root / ".github/workflows/ci.yml"
    file.rename(file.with_name('evil<img onerror="boom">\x1b\u202e.yml'))
    data = build(build_snapshot(str(root)))
    html = render_exposure(data)

    class Inspector(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tags = []
            self.attrs = []
            self.ids = set()
            self.hrefs = []
            self.counts = {}
            self.counter = None

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)
            self.attrs += attrs
            attrs = dict(attrs)
            if "id" in attrs:
                self.ids.add(attrs["id"])
            if "href" in attrs:
                self.hrefs.append(attrs["href"])
            self.counter = attrs.get("data-exposure-total")

        def handle_data(self, value):
            if self.counter and value.strip():
                self.counts[self.counter] = int(value)

    parser = Inspector()
    parser.feed(html)
    assert not {"script", "svg", "img", "iframe", "object", "link"} & set(parser.tags)
    assert not any(k.startswith("on") or k == "style" for k, v in parser.attrs)
    assert all(h.startswith("#") and h[1:] in parser.ids for h in parser.hrefs)
    assert (
        "details" in parser.tags
        and "summary" in parser.tags
        and "caption" in parser.tags
    )
    assert ("tabindex", "0") in parser.attrs
    assert parser.counts == data["summary"]
    assert "&lt;img" in html and "\x1b" not in html and "\u202e" not in html
    assert "No runtime evidence" in html


def test_render_and_build_make_no_network_requests(tmp_path, monkeypatch):
    import socket

    from hubgrard.exposure.graph import build
    from hubgrard.reporting.html_report import render_exposure

    def forbidden(*args, **kwargs):
        raise AssertionError("Network call attempted")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    data = build(build_snapshot(str(repo(tmp_path))))
    html = render_exposure(data)
    assert "connect-src 'none'" in html and "url(" not in html
    assert render_exposure(data) == html


def test_large_graph_html_truncation_json_retained(tmp_path):
    from hubgrard.exposure.graph import build
    from hubgrard.exposure.viewmodel import project
    from hubgrard.reporting.html_report import render_exposure

    jobs = "".join(
        f"  job_{i:03}:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
        for i in range(105)
    )
    data = build(
        build_snapshot(
            str(repo(tmp_path, text="on: push\npermissions: write-all\njobs:\n" + jobs))
        )
    )
    view = project(data)
    assert (
        data["summary"]["jobs"] == 105
        and len(view["jobs"]) == 100
        and view["omitted_jobs"] == 5
    )
    assert "5 jobs omitted from HTML" in render_exposure(data)
    assert (
        project(build(build_snapshot(str(tmp_path / "repo")), job="job_104"))[
            "summary"
        ]["jobs"]
        == 1
    )


def test_cli_formats_filters_and_safe_output(tmp_path, capsys):
    from hubgrard.cli import main

    root = repo(tmp_path)
    assert main(["exposure", str(root), "--format", "json", "--job", "read_job"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["declared_grants"] == 1
    output = tmp_path / "report.html"
    assert (
        main(["exposure", str(root), "--format", "html", "--output", str(output)]) == 0
    )
    assert output.exists()
    assert (
        main(["exposure", str(root), "--format", "html", "--output", str(output)]) == 2
    )
    assert main(["exposure", str(root), "--output", str(root / "bad.json")]) == 2
    assert not (root / "bad.json").exists()
    assert main(["exposure", str(root), "--job", "not_found"]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_partial_scan_does_not_claim_removed_access(tmp_path):
    from hubgrard.reporting.comparison_report import review

    base = repo(tmp_path, "base")
    head = repo(tmp_path, "head", "on: [\n")
    report = review(str(base), str(head))
    assert report["decision"] == "INCOMPLETE"
    assert report["exposure"]["comparison_status"] == "incomplete"
    assert report["exposure"]["changes"] == []


def test_policy_decisions_preserved(tmp_path):
    from hubgrard.policy.decisions import decide
    from hubgrard.reporting.comparison_report import review

    base = repo(tmp_path, "base")
    head = repo(tmp_path, "head", WORKFLOW.replace("{contents: read}", "write-all"))
    report = review(str(base), str(head))
    assert report["decision"] == "BLOCKED"
    assert report["decision"] == decide(True, report["policy_results"], False, True)[0]
    assert report["exposure"]["changes"]


def test_grant_changes_and_removed_job_links(tmp_path):
    from hubgrard.exposure.graph import build, compare, validate
    from hubgrard.reporting.html_report import render_exposure

    base = build(build_snapshot(str(repo(tmp_path, "base"))))
    text = WORKFLOW[: WORKFLOW.index("  write_job:")].replace(
        "contents: read", "contents: write"
    )
    head = build(build_snapshot(str(repo(tmp_path, "head", text))))
    compare(base, head)
    validate(head)
    assert {c["change_type"] for c in head["changes"]} == {
        "NEW_POTENTIAL_ACCESS",
        "REMOVED_OR_REDUCED_GRANT",
    }
    assert all(
        c["job_anchor"] is None for c in head["changes"] if c["job_id"] == "write_job"
    )
    assert "job outside this view" in render_exposure(head)


def test_unknown_transition_is_not_asserted_access(tmp_path):
    from hubgrard.exposure.graph import build, compare

    before = build(build_snapshot(str(repo(tmp_path, "base"))))
    after = build(
        build_snapshot(
            str(
                repo(
                    tmp_path,
                    "head",
                    WORKFLOW.replace("    permissions: {contents: read}\n", ""),
                )
            )
        )
    )
    compare(before, after)
    assert {c["change_type"] for c in after["changes"]} == {"UNKNOWN_TRANSITION"}


def test_repeated_actions_and_bounded_html_rows(tmp_path):
    from hubgrard.exposure.graph import build
    from hubgrard.exposure.viewmodel import project

    text = WORKFLOW + "      - uses: actions/checkout@v4\n" * 10
    data = build(build_snapshot(str(repo(tmp_path, text=text))))
    job = next(j for j in data["jobs"] if j["job_id"] == "write_job")
    assert len({s["id"] for s in job["steps"]}) == 11
    assert [s["position"] for s in job["steps"]] == list(range(1, 12))
    view = next(j for j in project(data)["jobs"] if j["job_id"] == "write_job")
    assert len(view["rows"]) == 100
    assert view["omitted_rows"] == len(job["grants"]) * 11 - 100


def test_unverified_runtime_records_rejected(tmp_path):
    import pytest

    from hubgrard.exposure.graph import build, validate
    from hubgrard.models import InputError

    data = build(build_snapshot(str(repo(tmp_path))))
    data["jobs"][0]["observed"] = "Cloud access verified"
    with pytest.raises(InputError):
        validate(data)


def test_exposure_limits_fail_closed(tmp_path, capsys):
    from hubgrard.cli import main

    root = repo(tmp_path, text=WORKFLOW + "      - run: echo bounded\n" * 100)
    assert main(["exposure", str(root)]) == 2
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert json.loads(captured.out)["analysis_status"] == "incomplete"


def test_cli_reuses_unsafe_input_rejection(tmp_path, capsys):
    from hubgrard.cli import main

    root = repo(tmp_path, text="on: push\non: pull_request\n")
    assert main(["exposure", str(root)]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["analysis_status"] == "incomplete"
    file = root / ".github/workflows/ci.yml"
    file.unlink()
    file.symlink_to(tmp_path / "missing")
    assert main(["exposure", str(root)]) == 2
    assert json.loads(capsys.readouterr().out)["analysis_status"] == "incomplete"
    file.unlink()
    file.write_bytes(b"#" * (256 * 1024 + 1))
    assert main(["exposure", str(root)]) == 2
    assert json.loads(capsys.readouterr().out)["analysis_status"] == "incomplete"


def test_no_workflows_is_not_a_clean_scan(tmp_path, capsys):
    from hubgrard.cli import main

    assert main(["exposure", str(tmp_path)]) == 2
    assert json.loads(capsys.readouterr().out)["source_status"] == "no_workflows"


def test_graph_limit_rejects_instead_of_truncating(tmp_path, monkeypatch):
    import pytest

    import hubgrard.exposure.graph as graph
    from hubgrard.models import InputError

    snapshot = build_snapshot(str(repo(tmp_path)))
    monkeypatch.setattr(graph, "MAX_NODES", 3)
    with pytest.raises(InputError, match="node limit"):
        graph.build(snapshot)
